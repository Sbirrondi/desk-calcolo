"""Agente FX, parte in Python: cambi visti da un investitore in euro, carry, posizionamento e idee di scenario.

Per ogni valuta contro l'euro (dollaro, yen, sterlina, franco, dollaro australiano e canadese):

- **dove siamo**: cambio di riferimento BCE, variazione a 20 e 60 sedute, posizione nel range di un anno,
  volatilità realizzata a 3 mesi (annua);
- **carry**: tasso a breve dell'euro (€STR, BCE) meno quello dell'altra valuta (SOFR; tassi ufficiali dalla BRI),
  e il rapporto carry/volatilità; per il dollaro anche il differenziale a 2 anni (Treasury meno curva euro AAA);
- **posizionamento**: CFTC Traders in Financial Futures (API pubblica Socrata), posizione netta dei fondi a leva in %
  dell'open interest e percentile su 3 anni; «affollato» oltre i percentili scritti nei parametri;
- **book**: quanto vale per il book (in euro) un −5% di ogni valuta estera, dal pacchetto di `desk dati`;
- **idee**: regole fisse, non opinioni. «Tendenza con carry» quando carry e tendenza a 60 sedute vanno nello stesso
  verso e il posizionamento non è già affollato da quella parte; «inversione» quando il posizionamento è estremo nel
  verso della tendenza e le ultime 20 sedute vanno contro. Ogni idea ha ingresso, stop a 1,5 deviazioni mensili,
  obiettivo, orizzonte, invalidazione e il nozionale che rispetta la perdita massima per idea;
- **scenari delle banche centrali**: per le decisioni vicine, l'esito prezzato da Polymarket e la sorpresa più
  probabile, con il verso atteso sul cambio contro l'euro e la mossa tipica di un giorno.

Le probabilità e il giudizio sulle idee li aggiunge l'analista FX (Claude, subagente `fx`), mai il codice.
Esce in `dati/fx/AAAA-MM-GG.json`, `dati/fx/ultimo.json` e `dati/fx/ultimo.md`. Solo fonti gratuite; la rete è in
`scarica_*`. Va lanciato dopo `desk dati`, `desk alternativi`, `desk banche-centrali` e `desk apertura-macro`.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from statistics import pstdev
from typing import Any, Callable

from . import agente_macro as am
from . import macro_sensori as ms
from .cftc_tff import leggi_cftc, leggi_raccolta, percentile, posizionamento  # noqa: F401  (B-120: condivise)
from .config import Config

VALUTE = ("USD", "JPY", "GBP", "CHF", "AUD", "CAD")
NOMI = {"USD": "dollaro", "JPY": "yen", "GBP": "sterlina", "CHF": "franco", "AUD": "dollaro australiano",
        "CAD": "dollaro canadese", "EUR": "euro"}
BCE_CAMBI = ("https://data-api.ecb.europa.eu/service/data/EXR/D.{valute}.EUR.SP00.A"
             "?startPeriod={inizio}&format=csvdata")
# Riserva gratuita senza chiave: Frankfurter ripubblica gli stessi cambi di riferimento BCE (16:00 CET) in JSON.
FRANKFURTER = "https://api.frankfurter.dev/v1/{inizio}..?base=EUR&symbols={valute}"
ATTESE_CAMBI = (10, 30)  # secondi tra i tentativi sul BCE (il 22/12 un timeout ha lasciato FX senza cambi)
# Tasso a breve per valuta: SOFR (FRED o Fed di New York); per le altre il tasso ufficiale giornaliero della banca
# centrale dalla BRI (desk/ricambi_fred.py), più aggiornato dei tassi overnight mensili dell'OCSE.
TASSI = {"USD": "SOFR", "GBP": "CBPOL_GB", "JPY": "CBPOL_JP", "CHF": "CBPOL_CH", "AUD": "CBPOL_AU",
         "CAD": "CBPOL_CA"}
TASSO_EUR = ("EST", "B.EU000A2X2A25.WT")
EUR_2A = ("YC", "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")
USA_2A = "DGS2"
# CFTC Traders in Financial Futures, solo futures: codice del contratto per valuta (contro dollaro).
CFTC_API = ("https://publicreporting.cftc.gov/resource/gpe5-46if.json?cftc_contract_market_code={codice}"
            "&$order=report_date_as_yyyy_mm_dd%20DESC&$limit={n}")
CFTC_CODICI = {"EUR": "099741", "JPY": "097741", "GBP": "096742", "CHF": "092741", "AUD": "232741",
               "CAD": "090741"}
BANCA_VALUTA = {"fed": "USD", "bce": "EUR", "boe": "GBP", "boj": "JPY"}

PREDEFINITI: dict[str, Any] = {
    "giorni_storia": 420,           # cambi: un anno di range più le 63 sedute della volatilità
    "settimane_cftc": 156,          # tre anni di posizionamento per i percentili
    "percentile_affollato": 90,     # oltre (o sotto 100 - questo) il posizionamento è affollato
    "soglia_tendenza_60g_pct": 1.5,  # variazione minima a 60 sedute per parlare di tendenza
    "soglia_carry_su_vol": 0.15,    # carry annuo / volatilità annua minimo per contare il carry
    "stop_deviazioni_mensili": 1.5,
    "obiettivo_volte_stop": 2.0,
    "orizzonte_giorni": 60,
    # Il tetto di perdita per idea sta solo nella configurazione privata (limiti in config/desk.yaml): il giro
    # pubblico esce senza taglia (livelli, stop e perdita per unità) e `mattino_pubblico.rifinisci` la aggiunge.
    "perdita_max_idea_eur": None,
    "shock_book_pct": 5.0,
    "giorni_scenari": 45,
    "prob_min_sorpresa": 0.05,
    "giorni_tasso_vecchio": 120,    # un tasso più vecchio non si usa per il carry
}


def parametri(config: Config) -> dict[str, Any]:
    from .conto_ue import parametri as conto

    return {**PREDEFINITI, **(config.dati.get("agente_fx") or {}), "conto_ue": conto(config)}


# ---------------------------------------------------------------- lettura delle fonti

def leggi_frankfurter(testo: str) -> dict[str, dict[date, float]]:
    """JSON di Frankfurter: {"rates": {"AAAA-MM-GG": {"USD": 1.07, ...}}} (unità per 1 euro)."""
    uscita: dict[str, dict[date, float]] = {}
    for giorno, valori in (json.loads(testo).get("rates") or {}).items():
        for valuta, v in (valori or {}).items():
            try:
                uscita.setdefault(valuta, {})[date.fromisoformat(giorno[:10])] = float(v)
            except (ValueError, TypeError):
                continue
    return uscita


def leggi_cambi_bce(testo: str) -> dict[str, dict[date, float]]:
    """CSV del BCE Data Portal con più valute: colonne CURRENCY, TIME_PERIOD, OBS_VALUE (unità per 1 euro)."""
    uscita: dict[str, dict[date, float]] = {}
    for r in csv.DictReader(io.StringIO(testo)):
        try:
            uscita.setdefault(r["CURRENCY"], {})[date.fromisoformat(r["TIME_PERIOD"][:10])] = float(r["OBS_VALUE"])
        except (KeyError, ValueError, TypeError):
            continue
    return uscita


# ---------------------------------------------------------------- calcoli

def _ordinata(serie: dict[date, float]) -> list[tuple[date, float]]:
    return sorted((g, v) for g, v in (serie or {}).items() if v and v > 0)


def stato_cambio(serie: dict[date, float]) -> dict | None:
    """Livello, variazioni a 20 e 60 sedute, range a un anno, volatilità a 63 sedute (annua, %)."""
    s = _ordinata(serie)
    if len(s) < 64:
        return None
    ultimo_g, ultimo = s[-1]
    anno = [v for g, v in s if g > ultimo_g - timedelta(days=365)]
    rend = [math.log(s[i][1] / s[i - 1][1]) for i in range(len(s) - 63, len(s))]
    vol = pstdev(rend) * math.sqrt(252) * 100
    minimo, massimo = min(anno), max(anno)
    return {"data": ultimo_g.isoformat(), "valore": round(ultimo, 4),
            "var_20g": round(100 * (ultimo / s[-21][1] - 1), 2), "var_60g": round(100 * (ultimo / s[-61][1] - 1), 2),
            "min_1a": round(minimo, 4), "max_1a": round(massimo, 4),
            "pos_range_pct": round(100 * (ultimo - minimo) / (massimo - minimo)) if massimo > minimo else 50,
            "vol_3m": round(vol, 2),
            # un punto a settimana sull'ultimo anno, per i grafici di Hub e del cruscotto
            "storia": [[g.isoformat(), round(v, 4)] for g, v in [x for x in s if x[0] > ultimo_g - timedelta(days=365)][::-5][::-1]]}


def ultimo_tasso(serie: dict[date, float], oggi: date, giorni_vecchio: int, fonte: str | None = None) -> dict | None:
    u = ms._ultimo(serie or {})
    if not u:
        return None
    return {"data": u[0].isoformat(), "valore": round(u[1], 3), "vecchio": (oggi - u[0]).days > giorni_vecchio,
            "fonte": fonte}


def _segno(x: float | None, soglia: float = 0.0) -> int:
    if x is None or abs(x) < soglia:
        return 0
    return 1 if x > 0 else -1


def affollamento_coppia(valuta: str, cftc: dict[str, dict | None]) -> tuple[int, str | None]:
    """Verso affollato sulla coppia EUR/valuta (+1 = euro su). Per EURUSD conta il posizionamento sull'euro; per le
    altre quello sulla valuta (contro dollaro): lunghi yen affollati = corti EURJPY affollati."""
    if valuta == "USD":
        pos, di = cftc.get("EUR"), "euro"
        verso = {"lungo": 1, "corto": -1}.get((pos or {}).get("affollato"), 0)
    else:
        pos, di = cftc.get(valuta), NOMI[valuta]
        verso = {"lungo": -1, "corto": 1}.get((pos or {}).get("affollato"), 0)
    if not verso:
        return 0, None
    return verso, f"fondi a leva {pos['affollato']} {di} al {pos['percentile']}° percentile su {pos['settimane']} settimane"


def coppie(cambi: dict[str, dict[date, float]], tassi: dict[str, dict | None], cftc: dict[str, dict | None],
           p: dict) -> dict[str, dict]:
    """Quadro per coppia EUR/valuta: stato, carry (euro meno valuta, pp annui), carry/vol, affollamento."""
    uscita = {}
    eur = tassi.get("EUR")
    for v in VALUTE:
        st = stato_cambio(cambi.get(v) or {})
        if not st:
            continue
        t = tassi.get(v)
        carry = None
        if eur and t and not eur["vecchio"] and not t["vecchio"]:
            carry = round(eur["valore"] - t["valore"], 2)
        verso_folla, folla = affollamento_coppia(v, cftc)
        uscita[v] = {"coppia": f"EUR{v}", "ticker": f"EUR{v}=X", "nome": f"euro/{NOMI[v]}", **st,
                     "tasso_eur": eur, "tasso_valuta": t, "carry_pp": carry,
                     "carry_su_vol": round(carry / st["vol_3m"], 2) if carry is not None and st["vol_3m"] else None,
                     "posizionamento": cftc.get("EUR" if v == "USD" else v), "verso_affollato": verso_folla,
                     "affollamento": folla}
    return uscita


def _idea(c: dict, verso: int, tipo: str, motivi: list[str], p: dict, oggi: date) -> dict:
    """Ingresso all'ultimo cambio, stop a k deviazioni mensili, obiettivo a m volte lo stop."""
    dev_mese = c["vol_3m"] / math.sqrt(12)                  # % in un mese
    stop_pct = round(p["stop_deviazioni_mensili"] * dev_mese, 2)
    ob_pct = round(p["obiettivo_volte_stop"] * stop_pct, 2)
    x = c["valore"]
    stop, obiettivo = x * (1 - verso * stop_pct / 100), x * (1 + verso * ob_pct / 100)
    cifre = 4 if x < 10 else 2
    lato = "long" if verso > 0 else "short"
    from .prob_barriere import probabilita

    pr = probabilita(x, stop, obiettivo, c["vol_3m"], round(p["orizzonte_giorni"] * 252 / 365)) or {}
    return {"p_obiettivo": pr.get("p_obiettivo"), "p_successo": pr.get("p_successo"),
            "vol_pct": c["vol_3m"], "sedute": round(p["orizzonte_giorni"] * 252 / 365),
            "carry_idea_pp": None if c.get("carry_pp") is None else round(verso * c["carry_pp"], 2),
            "id": f"{oggi.isoformat()}-fx-{c['coppia'].lower()}-{lato}", "coppia": c["coppia"], "ticker": c["ticker"],
            "tipo": tipo, "lato": lato, "verso": f"euro {'su' if verso > 0 else 'giù'} contro {c['nome'].split('/')[1]}",
            "ingresso": round(x, cifre), "data_prezzo": c["data"], "stop": round(stop, cifre), "stop_pct": stop_pct,
            "obiettivo": round(obiettivo, cifre), "obiettivo_pct": ob_pct,
            "scadenza": (oggi + timedelta(days=p["orizzonte_giorni"])).isoformat(),
            "nozionale_eur": nozionale(p["perdita_max_idea_eur"], stop_pct),
            "motivi": motivi,
            "invalidazione": f"chiusura {'sotto' if verso > 0 else 'sopra'} {_num(stop, cifre)} o scadenza senza obiettivo"
                             + ("; posizionamento che rientra dagli estremi" if tipo == "inversione" else "")}


def nozionale(perdita_max: float | None, stop_pct: float | None) -> float | None:
    """Nozionale in euro che perde `perdita_max` allo stop; None senza tetto (giro pubblico) o senza stop."""
    return round(perdita_max / (stop_pct / 100), -2) if perdita_max and stop_pct else None


def aggiungi_taglia(esito: dict, perdita_max: float | None) -> bool:
    """Nel privato: nozionale per le idee che non l'hanno (uscite dal giro pubblico) e tetto nei parametri."""
    if not perdita_max:
        return False
    cambiato = False
    for i in esito.get("idee") or []:
        if i.get("nozionale_eur") is None and i.get("stop_pct"):
            i["nozionale_eur"] = nozionale(perdita_max, i["stop_pct"])
            cambiato = True
    par = esito.setdefault("parametri", {})
    if par.get("perdita_max_idea_eur") != perdita_max:
        par["perdita_max_idea_eur"] = perdita_max
        cambiato = True
    return cambiato


def filtra_carry(lista: list[dict], quadro: dict, p: dict) -> tuple[list[dict], list[dict]]:
    """Toglie le idee perse in partenza per il carry sia a pronti col broker sia col micro future; a quelle perse solo
    a pronti scrive quale future usare (`desk/costi_fx.py`)."""
    from .costi_fx import controllo_idea

    tenute, scartate = [], []
    for i in lista:
        v = i["coppia"][3:]
        k = controllo_idea(quadro.get(v) or {}, v, 1 if i["lato"] == "long" else -1, i.get("sedute") or 41,
                           p.get("costi_fx"))
        if k:
            i["controllo_carry"] = k
        if k and k["persa_spot"] and (k["persa_future"] or not k["future"]):
            scartate.append({"coppia": i["coppia"], "lato": i["lato"], "tipo": i["tipo"],
                             "motivo": f"carry contro: {round(100 * k['effetto_spot'])} punti a pronti col broker, "
                                       + (f"{round(100 * k['effetto_future'])} col future"
                                          if k["effetto_future"] is not None else "nessun micro future")})
            continue
        tenute.append(i)
    return tenute, scartate


def prova_caso(lista: list[dict], p: dict, pagella: dict | None = None) -> list[dict]:
    """Regola (g) sulle idee FX: spot, carry dei benchmark (o col broker se c'è il conto UE)."""
    from .prova_caso_macro import applica
    return applica(lista, "fx (regole)", "spot", lambda i: i.get("carry_idea_pp"), p.get("prova_caso"), pagella)


def parametri_pubblici(p: dict, chiavi: tuple[str, ...]) -> dict:
    """I parametri scritti nel file: il tetto per idea solo se c'è (nel pubblico non c'è)."""
    return {k: p[k] for k in chiavi if k != "perdita_max_idea_eur" or p.get(k)}


def idee(quadro: dict[str, dict], p: dict, oggi: date) -> list[dict]:
    uscita = []
    for c in quadro.values():
        tend = _segno(c["var_60g"], p["soglia_tendenza_60g_pct"])
        breve = _segno(c["var_20g"])
        carry = _segno(c["carry_su_vol"], p["soglia_carry_su_vol"])
        folla = c["verso_affollato"]
        if tend and carry == tend and folla != tend:
            motivi = [f"{c['nome']} {_pct(c['var_60g'])} in 60 sedute",
                      f"carry {_pp(c['carry_pp'])} annui a favore (carry/vol {_num(c['carry_su_vol'])})"]
            if c["affollamento"]:
                motivi.append(c["affollamento"] + " (dall'altra parte)")
            uscita.append(_idea(c, tend, "tendenza con carry", motivi, p, oggi))
        elif folla and folla == tend and breve == -tend:
            motivi = [c["affollamento"], f"{c['nome']} {_pct(c['var_60g'])} in 60 sedute ma {_pct(c['var_20g'])} "
                      "nelle ultime 20"]
            if carry:
                motivi.append(f"carry {_pp(c['carry_pp'])} annui {'a favore' if carry == -tend else 'contro'}")
            uscita.append(_idea(c, -tend, "inversione", motivi, p, oggi))
    return uscita


# esito -> grado di «falco» (più alto = più restrittivo)
def _grado(esito: str) -> float | None:
    if esito == "tassi fermi":
        return 0.0
    m = re.match(r"(rialzo|taglio)(?: (\d+))?", esito or "")
    if not m:
        return None
    pb = float(m.group(2) or 25) / 25
    return pb if m.group(1) == "rialzo" else -pb


def scenari(riunioni: list[dict], quadro: dict[str, dict], reazione_bce: dict | None, p: dict) -> list[dict]:
    """Per le decisioni entro `giorni_scenari`: esito prezzato, sorpresa più probabile e verso sul cambio."""
    uscita = []
    for r in riunioni:
        valuta = BANCA_VALUTA.get(r.get("banca"))
        if not valuta or r.get("tra_giorni", 999) > p["giorni_scenari"] or not r.get("quote"):
            continue
        prezzato = r["quote"][0]
        altre = [q for q in r["quote"][1:] if q["prob"] >= p["prob_min_sorpresa"]]
        sc = {"banca": r["banca"], "nome": r["nome"], "giorno": r["giorno"], "valuta": valuta,
              "prezzato": prezzato["esito"], "prob_prezzato": prezzato["prob"], "sorpresa": None}
        if altre:
            s = altre[0]
            g0, g1 = _grado(prezzato["esito"]), _grado(s["esito"])
            if g0 is not None and g1 is not None and g0 != g1:
                falco = g1 > g0
                # sorpresa da falco rafforza la valuta della banca
                if valuta == "EUR":
                    effetti = [f"euro {'su' if falco else 'giù'} contro tutte"]
                    coppia = quadro.get("USD")
                else:
                    effetti = [f"EUR{valuta} {'giù' if falco else 'su'} ({NOMI[valuta]} {'più forte' if falco else 'più debole'})"]
                    coppia = quadro.get(valuta)
                mossa = None
                if valuta == "EUR" and reazione_bce and reazione_bce.get("mediana_assoluta_giorno"):
                    mossa = {"pct": reazione_bce["mediana_assoluta_giorno"], "fonte": "mediana EURUSD nei giorni BCE dal 2022"}
                elif coppia:
                    mossa = {"pct": round(coppia["vol_3m"] / math.sqrt(252), 2),
                             "fonte": f"una deviazione giornaliera di {coppia['coppia']} (vol a 3 mesi)"}
                sc["sorpresa"] = {"esito": s["esito"], "prob": s["prob"], "tono": "falco" if falco else "colomba",
                                  "effetto": "; ".join(effetti), "mossa_tipica": mossa}
        uscita.append(sc)
    return uscita


def impatto_book(book: dict | None, quadro: dict[str, dict], p: dict) -> dict | None:
    """Euro persi dal book se ogni valuta estera perde `shock_book_pct` contro l'euro (valori del pacchetto)."""
    esp = ((book or {}).get("esposizioni") or {}).get("valuta") or {}
    base = (book or {}).get("valuta_base", "EUR")
    if not esp:
        return None
    shock = p["shock_book_pct"] / 100
    righe = [{"valuta": v, "valore": round(x["valore"]), "peso_pct": round(x["peso_pct"], 1),
              "shock_eur": round(-shock * x["valore"])} for v, x in esp.items() if v != base]
    return {"data": book.get("data"), "valuta_base": base, "shock_pct": p["shock_book_pct"],
            "valore_lordo": book.get("valore_lordo"), "righe": sorted(righe, key=lambda r: r["shock_eur"])}


def componi(oggi: date, cambi: dict, tassi: dict, cftc_settimane: dict[str, list[dict]], riunioni: list[dict],
            reazione_bce: dict | None, book: dict | None, p: dict, diff_2a: dict | None = None,
            errori: dict | None = None) -> dict:
    """Tutto il quadro FX da dati già scaricati: funzione pura, la provano i test."""
    cftc = {v: posizionamento(s, p) for v, s in cftc_settimane.items()}
    quadro = coppie(cambi, tassi, cftc, p)
    from .conto_ue import arricchisci

    from .costi_fx import tabella, tabella_future

    lista, scartate = filtra_carry(idee(quadro, p, oggi), quadro, p)
    lista = arricchisci(lista, p.get("conto_ue"), p["perdita_max_idea_eur"],
                        (quadro.get("USD") or {}).get("valore"), quadro, p["orizzonte_giorni"])
    prova_caso(lista, p)
    return {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "coppie": quadro, "differenziale_2a": diff_2a, "cftc": cftc, "idee": lista,
            "scenari": scenari(riunioni, quadro, reazione_bce, p), "book": impatto_book(book, quadro, p),
            "costi_carry": tabella(quadro, p.get("costi_fx")), "scartate_carry": scartate,
            "future_rischio": tabella_future(quadro, p.get("costi_fx")),
            "parametri": parametri_pubblici(p, ("stop_deviazioni_mensili", "obiettivo_volte_stop", "perdita_max_idea_eur",
                                                "percentile_affollato")),
            "errori": errori or {}}


# ---------------------------------------------------------------- testo

def breve_ue(i: dict) -> str:
    """«, dal conto UE: 1OZ ×1, −384 € allo stop» per le righe del brief (vuota per le idee senza conto)."""
    u = i.get("ue") or {}
    if u.get("realizzabile") is None:
        return ""
    if not u["realizzabile"]:
        return ", non fattibile dal conto UE"
    quanto = f"×{u['quantita']}" if u.get("quantita") else f"{_migliaia(u['nozionale_eur'])} €"
    r = f", dal conto UE: {u.get('breve') or u['strumento']} {quanto}, −{u['perdita_stop_eur']} € allo stop"
    if (u.get("carry_broker_pp") or 0) < 0 < (u.get("carry_benchmark_pp") or 0):
        r += ", carry col broker contro"
    return r


def riga_ue(i: dict) -> str:
    """« Da un conto UE: …» per le idee nuove arricchite da `conto_ue` (vuota per le vecchie)."""
    u = i.get("ue") or {}
    if not u or u.get("realizzabile") is None:
        return ""
    if not u["realizzabile"]:
        return " **Da un conto UE: " + "; ".join(u.get("avvisi") or []) + ".**"
    r = (f" Da un conto UE: {i['strumento_ue']}, perdita allo stop ~{u['perdita_stop_eur']} €, leva "
         f"{_num(u['leva'], 1)}×")
    if u.get("carry_broker_pp") is not None:
        r += (f", carry col broker {u['carry_broker_pp']:+.2f} pp annui (benchmark {u['carry_benchmark_pp']:+.2f}), "
              f"{u['mantenimento_eur']:+d} € sull'orizzonte").replace(".", ",")
    return r + "." + ("".join(f" Attenzione: {a}." for a in u.get("avvisi") or []))


def _num(x, cifre=2) -> str:
    return "n.d." if x is None else f"{x:.{cifre}f}".replace(".", ",")


def _pct(x) -> str:
    return "n.d." if x is None else f"{x:+.1f}%".replace(".", ",")


def _pp(x) -> str:
    return "n.d." if x is None else f"{x:+.2f} pp".replace(".", ",")


def _migliaia(x: float) -> str:
    return f"{round(x):,}".replace(",", ".")


def righe_brief(a: dict) -> list[str]:
    """Al massimo 3 righe per la sezione Macro del brief, copiate così come sono."""
    r, c = [], a["coppie"]
    pezzi = []
    for v in ("USD", "JPY", "CHF", "GBP"):
        if c.get(v):
            x = c[v]
            pezzi.append(f"{x['nome']} {_num(x['valore'], 4 if x['valore'] < 10 else 2)} ({_pct(x['var_20g'])} in 20 s., "
                         f"carry {_pp(x['carry_pp'])})")
    if a.get("fonte_cambi") and a["fonte_cambi"] != "BCE":
        pezzi.append(f"cambi da {a['fonte_cambi'].split(' (')[0]}, BCE non disponibile")
    if a.get("differenziale_2a"):
        d = a["differenziale_2a"]
        pezzi.append(f"differenziale 2a USA-euro {_num(d['valore'])} pp ({_pp(d.get('var_20g'))} in 20 g)")
    if pezzi:
        g = next((x["data"] for x in c.values() if x.get("data")), None)
        quando = f" (cambi BCE del {g[8:10]}/{g[5:7]})" if g else ""
        r.append(f"**FX**{quando}: " + "; ".join(pezzi) + ".")
    b = a.get("book")
    if b and b["righe"]:
        x = b["righe"][0]
        r.append(f"**Cambio sul book**: {NOMI.get(x['valuta'], x['valuta'])} −{_num(b['shock_pct'], 0)}% contro euro "
                 f"≈ {_migliaia(x['shock_eur'])} € ({_num(x['peso_pct'], 0)}% del book in {x['valuta']}).")
    from .prova_caso_macro import breve
    pezzi = [f"{i['coppia']} {i['lato']} ({i['tipo']}, stop {_num(i['stop'], 4 if i['stop'] < 10 else 2)}"
             f"{breve_ue(i)}{breve(i)}{breve_carry(i)})" for i in a["idee"][:3]]
    pezzi += [f"{s['nome']} {s['giorno'][8:]}/{int(s['giorno'][5:7])}: prezzato {s['prezzato']} "
              f"{round(100 * s['prob_prezzato'])}%, sorpresa {s['sorpresa']['tono']} → {s['sorpresa']['effetto']}"
              for s in a["scenari"] if s.get("sorpresa")][:2]
    if pezzi:
        r.append("**Idee e scenari FX** (da vagliare): " + "; ".join(pezzi) + ".")
    return r


def breve_carry(i: dict) -> str:
    k = i.get("controllo_carry") or {}
    if not (k.get("persa_spot") and k.get("future")):
        return ""
    g = i.get("future_troppo_grande")
    if g:
        return (f", a pronti persa per il carry e un solo pacchetto {g['pacchetto']} perde {_migliaia(g['perdita_eur'])} € "
                f"allo stop, sopra il tetto per idea: niente future, resta in osservazione")
    return f", a pronti persa per il carry: meglio il micro future {k['future']}"


def riga_prova(i: dict) -> str:
    from .prova_caso_macro import riga
    return riga(i)


def in_markdown(a: dict) -> str:
    r = [f"# Cambi, carry e scenari del {a['data']}", "",
         "Numeri dal codice (`desk fx`): cambi di riferimento BCE, tassi €STR (BCE), SOFR (FRED o Fed di New York), "
         "tassi ufficiali (BRI), "
         "posizionamento CFTC (Traders in Financial Futures), quote Polymarket, book dal pacchetto. Le idee sono "
         "regole fisse da vagliare: le probabilità le mette l'analista FX.", "", "## Per il brief", ""]
    r += [f"- {x}" for x in righe_brief(a)] or ["- Nessun dato FX oggi."]
    r += ["", "## Coppie contro euro", "",
          "| Coppia | Data | Cambio | 20 sedute | 60 sedute | Range 1 anno | Vol 3m | Tasso euro | Tasso valuta | "
          "Carry euro−valuta | Carry/vol |", "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|"]
    for x in a["coppie"].values():
        cif = 4 if x["valore"] < 10 else 2
        tv = x["tasso_valuta"]
        r.append(f"| {x['coppia']} | {x['data']} | {_num(x['valore'], cif)} | {_pct(x['var_20g'])} | {_pct(x['var_60g'])} "
                 f"| {_num(x['min_1a'], cif)}–{_num(x['max_1a'], cif)} ({x['pos_range_pct']}%) | {_num(x['vol_3m'], 1)}% "
                 f"| {_num((x['tasso_eur'] or {}).get('valore'))}% | "
                 f"{_num((tv or {}).get('valore'))}%{' (' + (tv.get('fonte') or '') + ' ' + tv['data'] + ')' if tv else ''}"
                 f"{' vecchio' if tv and tv['vecchio'] else ''} | {_pp(x['carry_pp'])} | {_num(x['carry_su_vol'])} |")
    if a.get("fonte_cambi"):
        r += ["", f"Fonte dei cambi: {a['fonte_cambi']}"
                  + (f" ({'; '.join(a['avvisi_cambi'])})." if a.get("avvisi_cambi") else ".")]
    if a.get("differenziale_2a"):
        d = a["differenziale_2a"]
        r += ["", f"Differenziale a 2 anni USA meno euro AAA: **{_num(d['valore'])} pp** al {d['data']} "
                  f"({_pp(d.get('var_20g'))} in 20 giorni; fonte {d['fonte']})."]
    r += ["", "## Posizionamento CFTC (fondi a leva, futures contro dollaro)", "",
          "| Valuta | Settimana | Netto (contratti) | % open interest | Variazione | Percentile | Gestori (netto) | Stato |",
          "|---|---|---:|---:|---:|---:|---:|---|"]
    righe_cftc = [(v, x) for v, x in a["cftc"].items() if x]
    for v, x in righe_cftc:
        r.append(f"| {v} | {x['giorno']} | {_migliaia(x['leva_netto'])} | {_num(x['leva_pct_oi'], 1)}% | "
                 f"{_num(x['var_settimana_pp'], 1)} pp | {x['percentile']}° | {_migliaia(x['gestori_netto'])} | "
                 f"{'affollato ' + x['affollato'] if x['affollato'] else 'normale'} |")
    if not righe_cftc:
        r.append("| n.d. | | | | | | | |")
    r += ["", "## Idee di scenario (regole del codice, da vagliare)", ""]
    for i in a["idee"]:
        cif = 4 if i["ingresso"] < 10 else 2
        r.append(f"- **{i['coppia']} {i['lato']}** ({i['tipo']}): ingresso {_num(i['ingresso'], cif)} ({i['data_prezzo']}), "
                 f"stop {_num(i['stop'], cif)} (−{_num(i['stop_pct'])}%), obiettivo {_num(i['obiettivo'], cif)} "
                 f"(+{_num(i['obiettivo_pct'])}%), entro il {i['scadenza']}; "
                 + (f"nozionale per perdere al massimo {a['parametri']['perdita_max_idea_eur']} € allo stop: "
                    f"{_migliaia(i['nozionale_eur'])} €. " if i.get("nozionale_eur") and
                    a["parametri"].get("perdita_max_idea_eur") else
                    f"perdita allo stop {_num(i['stop_pct'])}% del nozionale. ")
                 + (f"Obiettivo toccato entro la scadenza per caso: {_num(100 * i['p_obiettivo'], 0)}%; chiusa in guadagno "
                    f"{_num(100 * i['p_successo'], 0)}%. " if i.get("p_obiettivo") is not None else "")
                 + f"Perché: {'; '.join(i['motivi'])}. Invalidazione: {i['invalidazione']}." + riga_ue(i)
                 + riga_prova(i))
    for x in a.get("scartate_carry") or []:
        r.append(f"- Scartata: {x['coppia']} {x['lato']} ({x['tipo']}), {x['motivo']}.")
    if not a["idee"]:
        r.append("- Nessuna coppia passa le regole oggi.")
    r += ["", "## Scenari delle banche centrali", ""]
    for s in a["scenari"]:
        riga = f"- **{s['nome']}** {s['giorno']}: prezzato {s['prezzato']} al {round(100 * s['prob_prezzato'])}%"
        if s.get("sorpresa"):
            so = s["sorpresa"]
            riga += (f"; sorpresa più probabile {so['esito']} al {round(100 * so['prob'])}% (da {so['tono']}): "
                     f"{so['effetto']}")
            if so.get("mossa_tipica"):
                riga += f"; mossa tipica ±{_num(so['mossa_tipica']['pct'])}% ({so['mossa_tipica']['fonte']})"
        else:
            riga += "; nessuna alternativa prezzata sopra la soglia"
        r.append(riga + ".")
    if not a["scenari"]:
        r.append(f"- Nessuna decisione con quote Polymarket nei prossimi {PREDEFINITI['giorni_scenari']} giorni.")
    b = a.get("book")
    r += ["", "## Il cambio sul book", ""]
    if b:
        r.append(f"Pacchetto del {b['data']}, valore lordo {_migliaia(b['valore_lordo'] or 0)} {b['valuta_base']}. "
                 f"Ogni valuta −{_num(b['shock_pct'], 0)}% contro euro:")
        r += [f"- {x['valuta']}: {_migliaia(x['valore'])} € ({_num(x['peso_pct'], 1)}%) → {_migliaia(x['shock_eur'])} €"
              for x in b["righe"]] or ["- tutto in euro"]
    else:
        r.append("- Book non disponibile nel pacchetto.")
    from .costi_fx import in_markdown as tabella_md, in_markdown_future

    r += tabella_md(a.get("costi_carry") or [])
    r += in_markdown_future(a.get("future_rischio") or [])
    if a["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in a["errori"].items()]
    return "\n".join(r) + "\n"


# ---------------------------------------------------------------- rete e file

def scarica_cambi(inizio: date, http: Callable[[str], str] = ms._http, dormi: Callable[[float], Any] = time.sleep
                  ) -> tuple[dict[str, dict[date, float]], str, list[str]]:
    """Cambi contro euro: BCE con nuovi tentativi, poi Frankfurter. Rende (cambi, fonte usata, avvisi)."""
    avvisi: list[str] = []
    for n, attesa in enumerate((*ATTESE_CAMBI, None), start=1):
        try:
            cambi = leggi_cambi_bce(http(BCE_CAMBI.format(valute="+".join(VALUTE), inizio=inizio.isoformat())))
            if cambi:
                if n > 1:
                    avvisi.append(f"BCE riuscito al tentativo {n}")
                return cambi, "BCE", avvisi
            errore = "risposta senza cambi"
        except Exception as e:  # noqa: BLE001  (timeout, 5xx, rete)
            errore = f"{type(e).__name__}: {e}"[:150]
        if attesa is not None:
            dormi(attesa)
    avvisi.append(f"BCE fallito dopo {len(ATTESE_CAMBI) + 1} tentativi ({errore}): cambi da Frankfurter")
    try:
        cambi = leggi_frankfurter(http(FRANKFURTER.format(inizio=inizio.isoformat(), valute=",".join(VALUTE))))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"BCE ({errore}) e Frankfurter ({type(e).__name__}: {e}) non rispondono"[:200]) from e
    if not cambi:
        raise RuntimeError(f"BCE ({errore}) e Frankfurter (risposta senza cambi) non rispondono")
    return cambi, "Frankfurter (cambi di riferimento BCE)", avvisi


def scarica_cftc(p: dict, http: Callable[[str], str] = ms._http,
                 archivio: dict | None = None) -> tuple[dict[str, list[dict]], dict]:
    from concurrent.futures import ThreadPoolExecutor

    def una(v):
        if isinstance(archivio, dict):
            righe = archivio.get(v)
            if not isinstance(righe, list):
                righe = []
            storia = leggi_cftc([r for r in righe if isinstance(r, dict)
                                 and r.get("cftc_contract_market_code") == CFTC_CODICI[v]])
            if len(storia) >= p["settimane_cftc"]:
                return v, storia[-p["settimane_cftc"]:], None
        try:
            return v, leggi_cftc(json.loads(http(CFTC_API.format(codice=CFTC_CODICI[v], n=p["settimane_cftc"])))), None
        except Exception as e:  # noqa: BLE001
            return v, None, f"{type(e).__name__}: {e}"[:200]
    dati, errori = {}, {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for v, s, err in pool.map(una, list(CFTC_CODICI)):
            if err:
                errori[f"CFTC {v}"] = err
            else:
                dati[v] = s
    return dati, errori


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True,
             http: Callable[[str], str] = ms._http) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    errori: dict[str, str] = {}
    fonte_cambi, avvisi_cambi = None, []
    try:
        cambi, fonte_cambi, avvisi_cambi = scarica_cambi(oggi - timedelta(days=p["giorni_storia"]), http)
    except Exception as e:  # noqa: BLE001
        cambi, errori["cambi BCE"] = {}, f"{type(e).__name__}: {e}"[:200]
    inizio_tassi = oggi - timedelta(days=200)
    from .ricambi_fred import scarica_con_ricambi

    fred, err_fred, fonti = scarica_con_ricambi([*TASSI.values(), USA_2A], inizio_tassi, http, oggi)
    errori.update(err_fred)
    tassi = {v: ultimo_tasso(fred.get(s) or {}, oggi, p["giorni_tasso_vecchio"], fonti.get(s, "FRED"))
             for v, s in TASSI.items()}
    diff_2a = None
    try:
        estr = am.leggi_csv_bce(http(am.BCE_API.format(flusso=TASSO_EUR[0], chiave=TASSO_EUR[1], inizio=inizio_tassi)))
        tassi["EUR"] = ultimo_tasso(estr, oggi, p["giorni_tasso_vecchio"], "BCE")
        eur2 = am.leggi_csv_bce(http(am.BCE_API.format(flusso=EUR_2A[0], chiave=EUR_2A[1], inizio=inizio_tassi)))
        diff_2a = am.differenza(am.punto(fred.get(USA_2A) or {}, "Treasury 2 anni", fonti.get(USA_2A, "FRED")),
                                am.punto(eur2, "Curva euro AAA 2 anni", "BCE"), "Differenziale 2 anni USA meno euro")
    except Exception as e:  # noqa: BLE001
        errori["tassi BCE"] = f"{type(e).__name__}: {e}"[:200]
    cftc, err_cftc = scarica_cftc(p, http, leggi_raccolta(config, oggi).get("tff"))
    errori.update(err_cftc)
    cartella = config.cartella_dati
    apertura = {}
    try:
        apertura = json.loads((cartella / "macro" / "apertura.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        errori["apertura macro"] = "dati/macro/apertura.json assente: scenari senza quote"
    bc = am._ultimo_json(cartella / "banche_centrali") or {}
    try:
        book = json.loads((cartella / "ultimo.json").read_text(encoding="utf-8")).get("book")
    except (OSError, ValueError):
        book = None
    esito = componi(oggi, cambi, tassi, cftc, apertura.get("riunioni") or [],
                    (bc.get("reazione") or {}).get("EURUSD=X"), book, p, diff_2a, errori)
    esito["fonte_cambi"], esito["avvisi_cambi"] = fonte_cambi, avvisi_cambi
    if scrivi:
        dest = cartella / "fx"
        dest.mkdir(parents=True, exist_ok=True)
        testo = json.dumps(esito, ensure_ascii=False, indent=1)
        (dest / f"{oggi.isoformat()}.json").write_text(testo, encoding="utf-8")
        (dest / "ultimo.json").write_text(testo, encoding="utf-8")
        (dest / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito

