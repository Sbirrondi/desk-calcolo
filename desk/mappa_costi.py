"""Mappa dei costi reali di un conto piccolo su IBKR: quanto deve rendere una strategia per sopravvivere.

Per ogni strumento, taglia d'ordine e durata dell'operazione calcola:
- il **costo di andata e ritorno** in % dell'ordine: commissioni minime, spread, tassa sulle transazioni, cambio;
- il **freno annuo** se la stessa somma ruota per tutto l'anno: costo × 252 / durata, con i rinnovi dei future;
- il **freno fiscale** rispetto a SPY tenuto: chi realizza ogni anno paga il 26% subito, chi tiene lo paga alla fine;
- la **zona**, sui soli costi (il freno fiscale vale uguale per tutti e si aggiunge a parte): «viva» se il freno sta sotto `SOGLIA_VIVA` (0,5 punti, la dimensione tipica di un vantaggio
  che sopravvive ai fattori noti), «stretta» fino a 2 punti, «morta» sopra.

Listini e spread vengono dai moduli del desk, con le loro fonti:
- `costi_reali.LISTINO`: minimi per ordine IBKR, Xetra 2,19 €, Milano 2,72 €, USA a scaglioni 0,37 $;
- `ucits.SPREAD_BPS`: 2 punti base per l'S&P 500 UCITS, 8 per gli altri ETF;
- `conto_piccolo` in `config/desk.yaml`: cambio con minimo 2 $, tassa sulle transazioni IT 0,2% (0,4% nel 2027 da
  confermare) e FR 0,4%;
- `costi_fx`: micro future 0,15 + 0,24 $ a lato.

Quelli marcati `ipotesi` (spread di azioni e opzioni, borsa CME del micro S&P) sono stime dichiarate, da sostituire
quando il desk avrà una misura.
"""
from __future__ import annotations

import math
from statistics import NormalDist

EURUSD = 1.17
TAGLIE_EUR = (500.0, 1000.0, 2500.0, 5000.0)
DURATE = (1, 5, 21, 63, 252)
SOGLIA_VIVA, SOGLIA_STRETTA = 0.5, 2.0
ALIQUOTA = 0.26

# costo per lato: (minimo per ordine in €, quota proporzionale, mezzo spread, tassa all'acquisto, cambio per lato in €)
STRUMENTI = {
    "azioni_usa_grandi": {"minimo": 0.37 / EURUSD, "per_azione_usd": 0.0035, "prezzo_usd": 150.0,
                          "mezzo_spread": 0.0002, "tassa_acquisto": 0.0, "cambio": 2.0 / EURUSD,
                          "fonte": "IBKR Pro a scaglioni (costi_reali.LISTINO); spread 2 pb ipotesi; cambio 2 $ a lato"},
    "azioni_usa_grandi_dollari_tenuti": {"minimo": 0.37 / EURUSD, "per_azione_usd": 0.0035, "prezzo_usd": 150.0,
                                          "mezzo_spread": 0.0002, "tassa_acquisto": 0.0, "cambio": 0.0,
                                          "fonte": "come sopra, senza cambio a ogni operazione"},
    "azioni_italia": {"minimo": 2.72, "quota": 0.0005, "mezzo_spread": 0.0005, "tassa_acquisto": 0.002, "cambio": 0.0,
                      "fonte": "Milano 2,72 € (costi_reali); tassa 0,2% 2026, 0,4% nel 2027 da confermare; spread 5 pb ipotesi"},
    "azioni_francia": {"minimo": 3.0, "quota": 0.0005, "mezzo_spread": 0.0005, "tassa_acquisto": 0.004, "cambio": 0.0,
                       "fonte": "Parigi fissa 3 €; tassa 0,4% sopra 1 Mrd€; spread 5 pb ipotesi"},
    "azioni_xetra_amsterdam": {"minimo": 2.19, "quota": 0.0005, "mezzo_spread": 0.0005, "tassa_acquisto": 0.0,
                               "cambio": 0.0,
                               "fonte": "minimo come gli ETF Xetra 2,19 € (ipotesi per le azioni); nessuna tassa; spread 5 pb ipotesi"},
    "etf_ucits_sp500": {"minimo": 2.19, "quota": 0.0005, "mezzo_spread": 0.0001, "tassa_acquisto": 0.0, "cambio": 0.0,
                        "fonte": "Xetra 2,19 € (costi_reali); spread 2 pb (ucits.SPREAD_BPS)"},
    "etf_ucits_settore": {"minimo": 2.19, "quota": 0.0005, "mezzo_spread": 0.0004, "tassa_acquisto": 0.0, "cambio": 0.0,
                          "fonte": "Xetra 2,19 €; spread 8 pb (ucits.SPREAD_BPS_ALTRI)"},
    "opzioni_spy": {"per_contratto_usd": 0.67, "premio_usd": 500.0, "minimo": 1.0 / EURUSD, "mezzo_spread": 0.005,
                    "tassa_acquisto": 0.0, "cambio": 2.0 / EURUSD,
                    "fonte": "IBKR 0,65 $ + 0,02 $ di oneri a contratto, minimo 1 $; mezzo spread 0,5% del premio ipotesi"},
    "opzioni_titoli": {"per_contratto_usd": 0.67, "premio_usd": 300.0, "minimo": 1.0 / EURUSD, "mezzo_spread": 0.02,
                       "tassa_acquisto": 0.0, "cambio": 2.0 / EURUSD,
                       "fonte": "come sopra; mezzo spread 2% del premio ipotesi (titoli liquidi)"},
    "micro_future_sp500": {"per_contratto_usd": 0.62, "nozionale_usd": 5 * 6900.0, "mezzo_spread_usd": 0.625,
                           "rinnovi_anno": 4, "tassa_acquisto": 0.0, "cambio": 0.0,
                           "fonte": "IBKR 0,25 $ + borsa CME ~0,35 $ ipotesi + 0,02 $; mezzo tick 0,625 $; nozionale ~29.500 €"},
    "micro_future_euro": {"per_contratto_usd": 0.39, "nozionale_usd": 12500 * EURUSD, "mezzo_spread_usd": 0.625,
                          "rinnovi_anno": 4, "tassa_acquisto": 0.0, "cambio": 0.0,
                          "fonte": "costi_fx: 0,15 $ + 0,24 $ a lato (M6E); mezzo tick 0,625 $; nozionale 12.500 €"},
}


def andata_ritorno(nome: str, taglia: float) -> float | None:
    """Costo di un'operazione completa in % della taglia (frazione). None se la taglia è sotto il minimo dello strumento."""
    s = STRUMENTI[nome]
    if "nozionale_usd" in s:                                         # future: si compra un contratto, non una taglia
        noz = s["nozionale_usd"] / EURUSD
        lato = (s["per_contratto_usd"] + s["mezzo_spread_usd"]) / EURUSD
        return 2 * lato / noz
    if "per_contratto_usd" in s:                                      # opzioni: taglia = premio pagato
        contratti = max(1, round(taglia * EURUSD / s["premio_usd"]))
        comm = max(s["minimo"], contratti * s["per_contratto_usd"] / EURUSD)
        lato = comm / taglia + s["mezzo_spread"] + s["cambio"] / taglia
        return 2 * lato
    if "per_azione_usd" in s:
        azioni = taglia * EURUSD / s["prezzo_usd"]
        comm = max(s["minimo"], azioni * s["per_azione_usd"] / EURUSD)
    else:
        comm = max(s["minimo"], s["quota"] * taglia)
    lato = comm / taglia + s["mezzo_spread"] + s["cambio"] / taglia
    return 2 * lato + s["tassa_acquisto"]


def freno_annuo(nome: str, taglia: float, durata: int) -> float:
    """Punti percentuali l'anno persi se la somma ruota tutto l'anno con operazioni di `durata` sedute."""
    s = STRUMENTI[nome]
    giri = 252.0 / durata
    c = andata_ritorno(nome, taglia)
    if "rinnovi_anno" in s and durata > 63:                          # tenuto oltre la scadenza: rinnovi trimestrali
        return 100 * c * (giri + s["rinnovi_anno"] * (1 - 63.0 / durata))
    return 100 * c * giri


def freno_fiscale(rendimento: float = 0.08, anni: int = 10) -> float:
    """Punti l'anno che servono in più a chi realizza ogni anno (26% subito) per pareggiare chi tiene e paga alla fine."""
    tenere = 1 + ((1 + rendimento) ** anni - 1) * (1 - ALIQUOTA)
    netto_annuo = tenere ** (1 / anni) - 1                 # rendimento netto annuo di chi tiene
    lordo_serve = netto_annuo / (1 - ALIQUOTA)
    return 100 * (lordo_serve - rendimento)


def zona(punti: float) -> str:
    return "viva" if punti <= SOGLIA_VIVA else ("stretta" if punti <= SOGLIA_STRETTA else "morta")


def soglia_caso(n_prove: int, anni: float) -> float:
    """Information ratio annuo che il migliore di `n_prove` tentativi senza vantaggio raggiunge in media (Bailey e
    López de Prado): ((1−γ) Φ⁻¹(1−1/N) + γ Φ⁻¹(1−1/(N e))) / √anni."""
    g = 0.5772156649
    z = NormalDist().inv_cdf
    return ((1 - g) * z(1 - 1 / n_prove) + g * z(1 - 1 / (n_prove * math.e))) / math.sqrt(anni)


def mappa() -> list[dict]:
    fisco = freno_fiscale()
    out = []
    for nome in STRUMENTI:
        for taglia in TAGLIE_EUR:
            c = andata_ritorno(nome, taglia)
            riga = {"strumento": nome, "taglia_eur": taglia, "andata_ritorno_pct": round(100 * c, 3)}
            for d in DURATE:
                f = freno_annuo(nome, taglia, d)
                riga[f"freno_{d}"] = round(f, 2)
                riga[f"zona_{d}"] = zona(f)
            riga["freno_fiscale"] = round(fisco, 2)
            out.append(riga)
    return out


# ---------------------------------------------------------------- costi della mappa nel campionato del paper

# ETF USA a leva o sulla volatilità senza un equivalente UCITS: un conto UE non li compra (KID). Gli indici CBOE (BXM,
# CLL, PUT) sono proxy di ricerca: si replicano solo con opzioni, non si comprano così come sono.
NON_COMPRABILI_UE = {"TQQQ", "SOXL", "SVXY", "UVXY", "SQQQ", "VXX"}
TASSA_FRANCIA = (".PA",)
# Equivalente comprabile cercato il 24/12 (analisi/claude/2026-12-24-equivalenti-ue-verdetto.md): dove regge c'è una
# versione comprabile in gara; altrimenti la strategia resta «solo misura», con il motivo.
MOTIVI_UE = {"TQQQ": "versione comprabile con QQQ3 in gara (-qqq3)",
             "SOXL": "3SEM, il 3x europeo, scarta 9 punti l'anno",
             "SVXY": "nessun ETP corto sul VIX in Europa",
             "cboeidx:BXM": "la covered call UCITS di Global X ha correlazione 0,92, sotto 0,95",
             "cboeidx:CLL": "nessun collar mensile UCITS; il tail hedge annuo è un altro prodotto",
             "^PUT": "il PutWrite UCITS non è più quotato"}


def motivo_ue(simboli) -> str:
    return "; ".join(f"{s}: {MOTIVI_UE[s]}" if s in MOTIVI_UE else s for s in simboli)


def negoziati(strategia) -> list[str]:
    """Simboli che la strategia compra davvero: l'universo senza i segnali (`^`, `fonte:`), tranne gli indici dichiarati
    in `negoziabili:`."""
    if not hasattr(strategia, "universo"):
        return [strategia.ticker]
    eccezioni = set(getattr(strategia, "negoziabili", None) or [])
    return [x for x in strategia.universo if (not str(x).startswith("^") and ":" not in str(x)) or x in eccezioni]


def non_comprabili_ue(simboli) -> list[str]:
    return [s for s in simboli if s in NON_COMPRABILI_UE or str(s).startswith("^") or ":" in str(s)]


def strumento_di(simbolo: str) -> str:
    """Voce di `STRUMENTI` che costa come il simbolo comprato da un conto UE. Un ETF USA si compra nel suo equivalente
    UCITS su Xetra (S&P 500 a 2 pb, gli altri a 8 pb); un'azione USA in dollari tenuti; le cripto come ETP su Xetra."""
    s = str(simbolo)
    if s in ("SPY", "IVV", "VOO"):
        return "etf_ucits_sp500"
    if s.endswith(TASSA_FRANCIA):
        return "azioni_francia"
    if "." in s and s.split(".")[0][:2] in ("EX", "IB", "SX", "CS"):     # ETF UCITS iShares su Xetra e Amsterdam
        return "etf_ucits_settore"
    if s.endswith(".L"):
        return "etf_ucits_settore"                                      # ETF ed ETN a Londra: niente tassa di bollo
    if s.endswith((".DE", ".AS")):
        return "azioni_xetra_amsterdam"
    if "." in s:
        return "azioni_italia"                                          # Milano e Madrid: tassa 0,2%
    if s.endswith("-USD"):
        return "etf_ucits_settore"
    return "etf_ucits_settore" if len(s) <= 4 and s.isupper() and s in _ETF_USA else "azioni_usa_grandi_dollari_tenuti"


_ETF_USA = {"QQQ", "DIA", "IWM", "EFA", "EEM", "TLT", "IEF", "SHY", "GLD", "DBC", "VNQ", "XLK", "XLF", "XLE", "XLV",
            "XLI", "XLY", "XLP", "XLU", "XLB", "EWI", "EWG", "EWQ", "EWP", "EWU", "EWN", "EWL", "EWD", "EWJ", "EWA",
            "EWC", "EWH", "AGG", "LQD", "HYG"}


def costo_paper(strategia, gambe: int, aperture: int, costi_bps_scheda: float, capitale: float = 1000.0) -> dict:
    """Costo in più (frazione del capitale) rispetto a quello del paper, se ogni apertura costasse l'andata e ritorno
    della mappa sull'ordine vero (`capitale` / `gambe`). Il paper fa pagare `costi_bps` a ogni cambio (andata o
    ritorno); qui si conta anche l'uscita delle posizioni ancora aperte, come se si chiudesse oggi."""
    simboli = negoziati(strategia)
    comprabili = [s for s in simboli if s not in non_comprabili_ue(simboli)]
    taglia = capitale / max(1, gambe)
    costi = [andata_ritorno(strumento_di(s), taglia) for s in comprabili] or [None]
    costi = [c for c in costi if c is not None]
    ar = sum(costi) / len(costi) if costi else None
    out = {"gambe": gambe, "ordine_eur": round(taglia, 2), "non_comprabili_ue": non_comprabili_ue(simboli)}
    if ar is None:
        out["andata_ritorno_mappa"] = None
        out["costo_in_piu"] = None
        return out
    out["andata_ritorno_mappa"] = ar
    out["costo_in_piu"] = aperture * (ar - 2 * costi_bps_scheda / 10_000) * taglia / capitale
    return out
