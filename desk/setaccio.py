"""Setaccio notturno (B-319): ogni notte guarda le azioni quotate negli USA e in Europa e consegna pochi nomi da studiare.

Criteri, soglie e misura degli esiti sono scritti in `docs/SETACCIO.md` prima della prima corsa: qui si applicano e basta.
Gira nel repo pubblico (`python -m desk.setaccio corri`), solo su dati pubblici di Yahoo Finance. Nel privato `desk setaccio`
legge il risultato e dice a quale squadra va ogni nome. È un ordine di studio, non un segnale di acquisto.

Uscite in `dati/setaccio/`: `ultimo.json` (consegne della notte, primi e ultimi di ogni gruppo), `consegne.json` (registro),
`coorti/AAAA-MM-GG.csv.gz` (la classifica intera, una volta al mese), `esiti.json` (cosa è successo dopo), `tutti.csv.gz` (venerdì).
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from desk.bilanci import con_ricavi

VERSIONE = 4  # si alza quando cambia un criterio: gli esiti si contano per versione
CARTELLA = Path("dati") / "setaccio"
ARCHIVIO = Path(".cache") / "setaccio-bilanci.json.gz"  # nella cache delle Actions, non nel repo
URL = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/dati/setaccio/"

# ---------------------------------------------------------------- criteri (docs/SETACCIO.md)

BORSE = {"us": ["NMS", "NYQ", "NGM", "NCM", "ASE"], "gb": ["LSE"], "de": ["GER"], "fr": ["PAR"], "it": ["MIL"], "es": ["MCE"],
         "nl": ["AMS"], "be": ["BRU"], "ch": ["EBS"], "se": ["STO"], "no": ["OSL"], "dk": ["CPH"], "fi": ["HEL"], "at": ["VIE"],
         "pt": ["LIS"], "ie": ["ISE"], "pl": ["WSE"], "gr": ["ATH"], "cz": ["PRA"], "hu": ["BUD"]}
SETTORI = ["Basic Materials", "Communication Services", "Consumer Cyclical", "Consumer Defensive", "Energy", "Financial Services",
           "Healthcare", "Industrials", "Real Estate", "Technology", "Utilities"]
FINANZIARI = {"Financial Services", "Real Estate"}
VALUTE_EUROPA = {"EUR", "GBP", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "ISK", "RON", "USD"}
CAP_MIN, CAP_GRANDI, SCAMBI_MIN = 50e6, 2e9, 200e3   # euro; scambi = media giornaliera a tre mesi
PREZZO_MIN_USA = 1.0
GIORNI_PREZZO, GIORNI_BILANCIO = 7, 550
VOL_OFFERTA = 8.0        # volatilità annua a 21 sedute sotto la quale il titolo è quasi certamente sotto offerta
SALTO_ATTIVO = 3.0       # attivo triplicato o ridotto a un terzo: fusione o errore di unità, da verificare

SEGNI = {"noa_gr1a": -1, "noa_at": -1, "netis_at": -1, "eqnetis_at": -1, "cop_at": 1, "oaccruals_at": -1, "niq_be": 1,
         "sale_bev": 1, "fcf_me": 1, "niq_at_chg1": 1, "ocf_at_chg1": 1, "ret_12_1": 1}
PILASTRI = {
    "Europa": {"capitale": ["noa_gr1a", "noa_at"], "emissioni": ["netis_at", "eqnetis_at"],
               "cassa": ["cop_at", "oaccruals_at", "niq_be", "sale_bev"], "prezzo": ["fcf_me"],
               "miglioramento": ["niq_at_chg1", "ocf_at_chg1"], "momento": ["ret_12_1"]},
    "USA": {"capitale": ["noa_at"], "emissioni": ["netis_at", "eqnetis_at"], "cassa": ["cop_at", "sale_bev"]},
    "finanziari": {"redditivita": ["niq_be"], "momento": ["ret_12_1"], "emissioni": ["eqnetis_at"],
                   "miglioramento": ["niq_at_chg1"]},
}
PILASTRI_MINIMI = {"Europa": 5, "USA": 3, "finanziari": 3}
QUOTE = {"Europa piccole": 2, "Europa grandi": 1, "USA piccole": 1, "USA grandi": 1}   # nomi per notte
QUOTE_LUNEDI = {"Europa finanziari": 1, "USA finanziari": 1}
QUOTA_ALTA = 0.95        # si consegna solo dal 5% più alto del gruppo
MAX_SETTORE = 2          # per notte
RIPOSO_GIORNI = 180
ORIZZONTI = (21, 63, 126, 252)
RILETTURA_GIORNI, TEMPO_BILANCI_S = 14, 1200
COPERTURA_MIN = 0.10     # una misura presente in meno di una società su dieci è una voce sparita dalla fonte
# Versione 3: industria di Yahoo → materia prima da cui dipende l'utile. Solo un avviso accanto al nome, voto e scelta non cambiano.
MATERIE = {"petrolio": "BZ=F", "oro": "GC=F", "argento": "SI=F", "rame": "HG=F", "alluminio": "ALI=F", "acciaio": "HRC=F", "carbone": "MTF=F"}
INDUSTRIE = {"Oil & Gas E&P": "petrolio", "Oil & Gas Integrated": "petrolio", "Oil & Gas Drilling": "petrolio", "Gold": "oro",
             "Other Precious Metals & Mining": "oro", "Silver": "argento", "Copper": "rame", "Other Industrial Metals & Mining": "rame",
             "Aluminum": "alluminio", "Steel": "acciaio", "Thermal Coal": "carbone", "Coking Coal": "carbone"}
# Avvisi accanto al nome (versioni 3 e 4): colonna → cosa vuol dire. Non cambiano né voto né scelta.
SEGNALI = {"materia": "utile legato a una materia prima sopra la sua media",
           "cassa_opposta": "utile operativo positivo ma cassa della gestione negativa",
           "straordinari": "utile gonfiato da voci fuori dalla gestione"}
QUOTA_STRAORDINARI = 0.25   # voci fuori gestione su utile prima delle imposte, o utile oltre quello normalizzato
SEDUTE_ANNO, SEDUTE_MEDIA_MIN = 252, 1000   # media dell'ultimo anno contro la media di cinque anni, con almeno quattro di storia
MINIMO_UNIVERSO, MINIMO_CLASSIFICATI = 3000, 2000   # sotto, la fonte è rotta: niente consegne

VOCI = ("TotalAssets", "CashCashEquivalentsAndShortTermInvestments", "CashAndCashEquivalents", "TotalDebt", "StockholdersEquity",
        "MinorityInterest", "TotalRevenue", "OperatingRevenue", "GrossProfit", "CostOfRevenue", "OperatingIncome", "ReconciledDepreciation", "ResearchAndDevelopment",
        "AccountsReceivable", "Inventory", "AccountsPayable", "NetIncome", "OperatingCashFlow", "FreeCashFlow",
        "NetIssuancePaymentsOfDebt", "NetCommonStockIssuance", "FinancingCashFlow")
TIPI = [f"annual{v}" for v in VOCI] + ["quarterlyNetIncome", "quarterlyTotalAssets", "quarterlyStockholdersEquity", "trailingFreeCashFlow",
                                    "quarterlyOperatingIncome", "quarterlyOperatingCashFlow"]
TIPI += [f"trailing{v}" for v in ("OperatingIncome", "OperatingCashFlow", "NetIncome")]
TIPI += [f"{p}{v}" for p in ("trailing", "annual") for v in ("PretaxIncome", "OtherIncomeExpense", "NormalizedIncome")]


# ---------------------------------------------------------------- universo

def _n(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _giorno(v) -> str | None:
    n = _n(v)
    return datetime.fromtimestamp(n, tz=timezone.utc).date().isoformat() if n else None


def unita(valuta: str | None) -> tuple[str | None, float]:
    """Valuta di Yahoo → (valuta, divisore del prezzo): i titoli di Londra sono quotati in penny."""
    return ("GBP", 100.0) if valuta in ("GBp", "GBX") else (valuta, 1.0)


def nome_base(nome: str | None) -> str:
    """Nome senza forma societaria né punteggiatura, per riconoscere la stessa società su due borse."""
    s = re.sub(r"[^a-z0-9 ]", " ", (nome or "").lower().replace(".", ""))
    s = re.sub(r"\b(inc|corp|corporation|company|co|plc|sa|se|ag|nv|spa|ab|asa|as|oyj|ltd|limited|the|publ|kgaa|holdings?|group|gruppe)\b", " ", s)
    return " ".join(s.split())


def fondo(nome: str, settore: str, area: str) -> bool:
    """Un fondo chiuso quotato (Scottish Mortgage, per esempio) è un paniere, non una società: fuori dai finanziari.
    Negli USA «Trust» da solo non basta: Northern Trust è una banca."""
    parole = r"\bfund\b" if area == "USA" else r"\b(trust|fund|vct)\b"
    return settore == "Financial Services" and bool(re.search(parole, nome, re.I))


def _peso(r: dict) -> float:
    return r["scambi_eur"] * (10.0 if r["area"] == "Europa" else 1.0)


def universo(quote: list[dict], cambi: dict[str, float]) -> tuple[list[dict], dict[str, int]]:
    """Le quotazioni dello screener ridotte a una riga per società, con i motivi di chi resta fuori.

    `cambi`: euro per unità di valuta. Fra più quotazioni della stessa società resta quella più scambiata; una europea vince su
    New York se vale almeno un decimo dei suoi scambi (ASML e Shell sono europee, Apple a Xetra no)."""
    scarti: dict[str, int] = {}
    buoni: dict[str, dict] = {}

    def fuori(perche: str) -> None:
        scarti[perche] = scarti.get(perche, 0) + 1

    for q in quote:
        valuta, div = unita(q.get("currency"))
        cap, prezzo, vol = _n(q.get("marketCap")), _n(q.get("regularMarketPrice")), _n(q.get("averageDailyVolume3Month"))
        area = "USA" if q["_regione"] == "us" else "Europa"
        if q.get("quoteType") != "EQUITY" or valuta not in cambi or not cap or not prezzo:
            fuori("senza prezzo, capitalizzazione o cambio")
            continue
        if area == "Europa" and q.get("financialCurrency") not in VALUTE_EUROPA:
            fuori("conti in valuta non europea")
            continue
        r = {"ticker": q["symbol"], "nome": q.get("longName") or q.get("shortName") or q["symbol"], "area": area,
             "settore": q["_settore"], "valuta": valuta, "prezzo": prezzo, "cap_eur": cap * cambi[valuta],
             "scambi_eur": (vol or 0.0) * prezzo / div * cambi[valuta], "conti": _giorno(q.get("earningsTimestamp"))}
        if fondo(r["nome"], r["settore"], area):
            fuori("fondi chiusi quotati")
        elif r["cap_eur"] < CAP_MIN:
            fuori("capitalizzazione sotto 50 milioni")
        elif r["scambi_eur"] < SCAMBI_MIN:
            fuori("scambi sotto 200 mila euro al giorno")
        elif area == "USA" and prezzo < PREZZO_MIN_USA:
            fuori("prezzo sotto 1 dollaro")
        else:
            k = nome_base(r["nome"]) or r["ticker"]
            if k in buoni:
                fuori("seconda quotazione della stessa società")
            if k not in buoni or _peso(r) > _peso(buoni[k]):
                buoni[k] = r
    return sorted(buoni.values(), key=lambda r: r["ticker"]), scarti


# ---------------------------------------------------------------- misure

def _ultimi(b: dict, voce: str, date_: list[str]) -> list[float | None]:
    d = b.get(f"annual{voce}") or {}
    return [_n(d.get(g)) for g in date_]


def _anno_prima(serie: dict, giorno: str) -> str | None:
    """La data della serie che cade un anno prima di `giorno` (±20 giorni)."""
    meta = date.fromisoformat(giorno) - timedelta(days=365)
    vicine = [g for g in serie if abs((date.fromisoformat(g) - meta).days) <= 20]
    return vicine[0] if vicine else None


def ricavi(b: dict) -> dict[str, float]:
    """I ricavi totali per data, completati con la stessa regola dell'Hub (`bilanci.con_ricavi`): dal 26/12/2026 Yahoo li lascia spesso
    vuoti e i ricavi operativi non sono sempre la stessa cosa (Philip Morris: accise comprese, due volte e mezzo)."""
    voci = {"Total Revenue": "TotalRevenue", "Operating Revenue": "OperatingRevenue", "Gross Profit": "GrossProfit", "Cost Of Revenue": "CostOfRevenue"}
    d = con_ricavi(pd.DataFrame({n: pd.Series(b.get(f"annual{v}") or {}, dtype=float) for n, v in voci.items()}).T)
    return d.loc["Total Revenue"].dropna().to_dict() if not d.empty else {}


def misure(b: dict, cap_eur: float | None, cambio_bilancio: float | None, oggi: date) -> tuple[dict[str, float], list[str]]:
    """Le misure di bilancio di una società e gli avvisi. Chi manca resta fuori dal dizionario, mai zero.

    `b`: voce di Yahoo → {data: valore}. Definizioni di Jensen, Kelly e Pedersen, adattate alle voci di Yahoo."""
    avvisi: list[str] = []
    m: dict[str, float | None] = {}
    anni = sorted(g for g, v in (b.get("annualTotalAssets") or {}).items() if (_n(v) or 0) > 0)
    if anni and (oggi - date.fromisoformat(anni[-1])).days <= GIORNI_BILANCIO:
        ora = anni[-1]
        prima = _anno_prima(b["annualTotalAssets"], ora)
        dd = [ora] + ([prima] if prima else [])

        def due(voce: str) -> list[float | None]:
            v = _ultimi(b, voce, dd)
            return v + [None] * (2 - len(v))

        at, cassa1, cassa2 = due("TotalAssets"), due("CashCashEquivalentsAndShortTermInvestments"), due("CashAndCashEquivalents")
        debito, capitale, terzi = due("TotalDebt"), due("StockholdersEquity"), due("MinorityInterest")
        cassa = [a if a is not None else c for a, c in zip(cassa1, cassa2)]
        noa = [None if None in (c, e) else (d or 0.0) + (t or 0.0) + e - c for d, t, e, c in zip(debito, terzi, capitale, cassa)]
        ric = ricavi(b).get(ora)
        ocf, ni = due("OperatingCashFlow"), due("NetIncome")
        if ni[0] is not None and (capitale[0] or 0) > 0:
            m["niq_be"] = ni[0] / 4 / capitale[0]   # chi pubblica solo ogni sei mesi; il trimestre, se c'è, lo sostituisce
        if at[1] and not 1 / SALTO_ATTIVO <= at[0] / at[1] <= SALTO_ATTIVO:
            avvisi.append("attivo cambiato di oltre tre volte")
        base = at[1] or at[0]
        if noa[0] is not None:
            m["noa_at"] = noa[0] / base
            if noa[1] is not None:
                m["noa_gr1a"] = (noa[0] - noa[1]) / at[0]
            if noa[0] > 0 and ric is not None:
                m["sale_bev"] = ric / noa[0]
        if due("FinancingCashFlow")[0] is not None:  # rendiconto presente: una voce assente vuol dire nessuna emissione
            azioni, prestiti = due("NetCommonStockIssuance")[0] or 0.0, due("NetIssuancePaymentsOfDebt")[0] or 0.0
            m["eqnetis_at"], m["netis_at"] = azioni / at[0], (azioni + prestiti) / at[0]
        op, amm, rs = due("OperatingIncome")[0], due("ReconciledDepreciation")[0], due("ResearchAndDevelopment")[0]
        cred, mag, forn = due("AccountsReceivable"), due("Inventory"), due("AccountsPayable")
        if None not in (op, amm) and None not in cred:
            circ = [c + (g or 0.0) - (f or 0.0) for c, g, f in zip(cred, mag, forn)]
            m["cop_at"] = (op + amm + (rs or 0.0) - (circ[0] - circ[1])) / at[0]
        if ocf[0] is not None and ni[0] is not None:
            m["oaccruals_at"] = (ni[0] - ocf[0]) / at[0]
        if None not in ocf and at[1]:
            m["ocf_at_chg1"] = ocf[0] / at[0] - ocf[1] / at[1]
        fcf_12 = sorted((b.get("trailingFreeCashFlow") or {}).items())
        fcf = _n(fcf_12[-1][1]) if fcf_12 else due("FreeCashFlow")[0]
        if fcf is not None and cap_eur and cambio_bilancio:
            m["fcf_me"] = fcf * cambio_bilancio / cap_eur
    elif anni:
        avvisi.append("bilancio vecchio")
    qn, qa, qe = (b.get(k) or {} for k in ("quarterlyNetIncome", "quarterlyTotalAssets", "quarterlyStockholdersEquity"))
    q = [g for g in sorted(qn) if _n(qn[g]) is not None]
    if q and (oggi - date.fromisoformat(q[-1])).days <= 270:
        g, p = q[-1], _anno_prima(qn, q[-1])
        if (_n(qe.get(g)) or 0) > 0:
            m["niq_be"] = _n(qn[g]) / _n(qe[g])
        if p and (_n(qa.get(g)) or 0) > 0 and (_n(qa.get(p)) or 0) > 0 and _n(qn[p]) is not None:
            m["niq_at_chg1"] = _n(qn[g]) / _n(qa[g]) - _n(qn[p]) / _n(qa[p])
    return {k: v for k, v in m.items() if v is not None and math.isfinite(v)}, avvisi


def misure_prezzo(s: pd.Series, oggi: date) -> tuple[dict[str, float], list[str]]:
    """Momento a 12 mesi saltando l'ultimo e volatilità annua a 21 sedute, su chiusure corrette per i dividendi."""
    s = s.dropna()
    if s.empty or (oggi - s.index[-1].date()).days > GIORNI_PREZZO:
        return {}, ["prezzo vecchio"]
    m, avvisi = {}, []
    if len(s) >= 22:
        m["vol_21"] = float(s.pct_change().iloc[-21:].std() * 252 ** 0.5 * 100)
        if m["vol_21"] < VOL_OFFERTA:
            avvisi.append("quasi fermo: forse sotto offerta")
    if len(s) >= 253:
        m["ret_12_1"] = float(s.iloc[-22] / s.iloc[-253] - 1)
    return m, avvisi


def scarti_materie(prezzi: pd.DataFrame, oggi: date) -> dict[str, float]:
    """Materia prima → quanto la media dell'ultimo anno supera la media di cinque anni. Chi ha poca storia o è fermo manca."""
    out = {}
    for nome, simbolo in MATERIE.items():
        s = prezzi[simbolo].dropna() if simbolo in prezzi else pd.Series(dtype=float)
        if len(s) >= SEDUTE_MEDIA_MIN and (oggi - s.index[-1].date()).days <= GIORNI_PREZZO:
            out[nome] = round(float(s.iloc[-SEDUTE_ANNO:].mean() / s.mean() - 1), 3)
    return out


def avviso_materia(industria: str | None, scarti: dict[str, float]) -> str:
    """«petrolio +12%» se l'utile dipende da una materia prima sopra la sua media, altrimenti vuoto."""
    nome = INDUSTRIE.get(industria or "")
    return f"{nome} {scarti[nome]:+.0%}" if scarti.get(nome, 0) > 0 else ""


def _insieme(b: dict, periodo: str, voci: tuple[str, str], oggi: date, giorni: int) -> tuple[float, float] | None:
    """Le due voci all'ultima data in cui ci sono entrambe, se non è più vecchia di `giorni`."""
    x, y = (b.get(periodo + v) or {} for v in voci)
    date_ = [g for g in sorted(set(x) & set(y)) if _n(x[g]) is not None and _n(y[g]) is not None]
    if not date_ or (oggi - date.fromisoformat(date_[-1])).days > giorni:
        return None
    return float(x[date_[-1]]), float(y[date_[-1]])


def avviso_cassa(b: dict, oggi: date) -> str:
    """Utile operativo positivo e cassa della gestione negativa nell'ultimo trimestre; dodici mesi per chi non pubblica trimestri."""
    for periodo, nome, giorni in (("quarterly", "ultimo trimestre", 270), ("trailing", "dodici mesi", 400)):
        v = _insieme(b, periodo, ("OperatingIncome", "OperatingCashFlow"), oggi, giorni)
        if v:
            return nome if v[0] > 0 > v[1] else ""
    return ""


def avviso_straordinari(b: dict, oggi: date) -> str:
    """Quanta parte dell'utile viene da fuori la gestione, se è almeno QUOTA_STRAORDINARI. Dodici mesi, o l'ultimo anno se mancano.

    Due letture, vale la più alta: voci non operative sull'utile prima delle imposte (quasi solo USA; la rivalutazione di Blue Bird sta
    qui, Yahoo non la chiama straordinaria) e utile netto oltre quello che Yahoo normalizza (l'unica per l'Europa)."""
    quote = []
    for voci in (("PretaxIncome", "OtherIncomeExpense"), ("NetIncome", "NormalizedIncome")):
        v = _insieme(b, "trailing", voci, oggi, 400) or _insieme(b, "annual", voci, oggi, GIORNI_BILANCIO)
        if v and v[0] > 0:
            quote.append(v[1] / v[0] if voci[1] == "OtherIncomeExpense" else 1 - v[1] / v[0])
    q = max(quote, default=0.0)
    return "" if q < QUOTA_STRAORDINARI else "tutto l'utile" if q >= 1 else f"{q:.0%} dell'utile"


def segnali(r: dict, b: dict, industria: str | None, materie: dict[str, float], oggi: date) -> dict[str, str]:
    """Gli avvisi di una società. Per banche, assicurazioni e immobiliari cassa e voci fuori gestione non dicono nulla."""
    fin = r["settore"] in FINANZIARI
    return {"materia": avviso_materia(industria, materie), "cassa_opposta": "" if fin else avviso_cassa(b, oggi),
            "straordinari": "" if fin else avviso_straordinari(b, oggi)}


# ---------------------------------------------------------------- classifica e consegne

def gruppo(r: dict) -> str:
    if r["settore"] in FINANZIARI:
        return f"{r['area']} finanziari"
    return f"{r['area']} {'grandi' if r['cap_eur'] >= CAP_GRANDI else 'piccole'}"


def _regole(g: str) -> str:
    return "finanziari" if g.endswith("finanziari") else g.split()[0]


def classifica(righe: list[dict]) -> pd.DataFrame:
    """Voto da 0 a 1 dentro ogni gruppo: media dei pilastri, ognuno media dei posti in classifica delle sue misure."""
    d = pd.DataFrame(righe)
    if d.empty:
        return d
    d["gruppo"] = [gruppo(r) for r in righe]
    pezzi = []
    for g, x in d.groupby("gruppo"):
        x, regole = x.copy(), _regole(g)
        nomi = []
        for p, voci in PILASTRI[regole].items():
            posti = [(x[v] * SEGNI[v]).rank(pct=True) for v in voci if v in x]
            x[f"p_{p}"] = pd.concat(posti, axis=1).mean(axis=1) if posti else np.nan
            nomi.append(f"p_{p}")
        medio = x[nomi].mean(axis=1).where(x[nomi].notna().sum(axis=1) >= PILASTRI_MINIMI[regole])
        x["voto"] = medio.rank(pct=True)
        pezzi.append(x)
    return pd.concat(pezzi).sort_values(["gruppo", "voto", "ticker"], ascending=[True, False, True], ignore_index=True)


def copertura(d: pd.DataFrame) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Quota di società con ogni misura, per gruppo, e le misure previste dai criteri che la fonte non dà quasi più."""
    quote, rotte = {}, []
    for g, x in d.groupby("gruppo"):
        voci = [v for p in PILASTRI[_regole(g)].values() for v in p]
        quote[g] = {v: round(float(x[v].notna().mean()), 2) if v in x else 0.0 for v in voci}
        rotte += [f"{g}: {v}" for v, q in quote[g].items() if q < COPERTURA_MIN]
    return quote, rotte


def scegli(d: pd.DataFrame, consegne: list[dict], oggi: date) -> list[dict]:
    """I nomi della notte: dal 5% più alto di ogni gruppo, mai consegnati negli ultimi 180 giorni, al massimo due per settore."""
    recenti = {c["ticker"] for c in consegne if (oggi - date.fromisoformat(c["data"])).days < RIPOSO_GIORNI}
    quote = QUOTE | (QUOTE_LUNEDI if oggi.weekday() == 0 else {})
    settori: dict[str, int] = {}
    out = []
    for g, quanti in quote.items():
        presi = 0
        for r in d[(d["gruppo"] == g) & (d["voto"] > QUOTA_ALTA)].to_dict("records"):
            if presi == quanti:
                break
            if r["ticker"] in recenti or r["avvisi"] or settori.get(r["settore"], 0) >= MAX_SETTORE:
                continue
            settori[r["settore"]] = settori.get(r["settore"], 0) + 1
            presi += 1
            out.append(scheda(r) | {"data": oggi.isoformat(), "versione": VERSIONE})
    return out


def scheda(r: dict) -> dict:
    """La riga leggibile di un titolo: niente NaN, numeri arrotondati."""
    base = {k: r[k] for k in ("ticker", "nome", "area", "gruppo", "settore", "valuta", "prezzo")}
    base |= {"cap_mln_eur": round(r["cap_eur"] / 1e6), "scambi_mila_eur": round(r["scambi_eur"] / 1e3), "voto": round(r["voto"], 3)}
    base["pilastri"] = {k[2:]: round(v, 2) for k, v in r.items() if k.startswith("p_") and v == v}
    base["misure"] = {k: round(r[k], 4) for k in (*SEGNI, "vol_21") if k in r and r[k] == r[k]}
    return base | {k: r[k] for k in SEGNALI if r.get(k)}


# ---------------------------------------------------------------- esiti

def rendimento(s: pd.Series, dal: date, h: int) -> float | None:
    """Rendimento in `h` sedute dalla prima chiusura dopo `dal` (la classifica esce a borse chiuse)."""
    s = s.dropna()
    s = s[s.index > pd.Timestamp(dal)]
    return float(s.iloc[h] / s.iloc[0] - 1) if len(s) > h else None


def esito_coorte(c: pd.DataFrame, prezzi: pd.DataFrame, dal: date, h: int) -> dict | None:
    """Dentro ogni gruppo: 10% più alto, 10% più basso e correlazione fra voto e rendimento, contro la media del gruppo.

    None finché l'orizzonte non è passato per almeno metà dei titoli. Chi non ha più prezzi si conta, non si nasconde."""
    c = c[c["voto"].notna()]
    r = pd.Series({t: rendimento(prezzi[t], dal, h) for t in c["ticker"] if t in prezzi}, dtype=float)
    x = c.set_index("ticker").assign(r=r)
    if x["r"].notna().mean() < 0.5:
        return None
    out = {}
    for g, y in x.groupby("gruppo"):
        v = y[y["r"].notna()]
        if len(v) < 20:
            continue
        rr = v["r"].clip(*v["r"].quantile([0.01, 0.99]))
        cima = v["voto"] > 0.9
        alto, basso = rr[cima], rr[v["voto"] <= 0.1]
        out[g] = {"titoli": len(v), "spariti": int(len(y) - len(v)), "media": round(rr.mean() * 100, 2),
                  "alto": round((alto.mean() - rr.mean()) * 100, 2), "basso": round((basso.mean() - rr.mean()) * 100, 2),
                  "correlazione": round(float(v["voto"].rank().corr(v["r"].rank())), 3)}
        avvisi = {k: v[k].fillna("") != "" for k in SEGNALI if k in v}
        if avvisi:  # gli stessi titoli in cima, divisi fra chi ha l'avviso e chi no
            avvisi["almeno_uno"] = pd.concat(avvisi, axis=1).any(axis=1)
            out[g]["avvisi"] = {k: {nome: {"titoli": int(chi.sum()), "alto": round((rr[chi].mean() - rr.mean()) * 100, 2) if chi.any() else None}
                                    for nome, chi in (("con", cima & a), ("senza", cima & ~a))} for k, a in avvisi.items()}
    return out or None


def aggiorna_esiti(esiti: dict, coorti: dict[str, pd.DataFrame], consegne: list[dict], prezzi: pd.DataFrame) -> dict:
    """Aggiunge gli orizzonti appena finiti. Un esito scritto non si ricalcola."""
    e = {"coorti": dict(esiti.get("coorti") or {}), "consegne": dict(esiti.get("consegne") or {})}
    for giorno, c in coorti.items():
        for h in ORIZZONTI:
            k = f"{giorno}|{h}"
            if k not in e["coorti"] and (v := esito_coorte(c, prezzi, date.fromisoformat(giorno), h)):
                e["coorti"][k] = v
    for x in consegne:
        dal = date.fromisoformat(x["data"])
        prima = [g for g in coorti if g <= x["data"]]
        for h in ORIZZONTI:
            k = f"{x['data']}|{x['ticker']}|{h}"
            if k in e["consegne"] or not prima or x["ticker"] not in prezzi:
                continue
            mio = rendimento(prezzi[x["ticker"]], dal, h)
            if mio is None:
                continue
            c = coorti[max(prima)]
            pari = [rendimento(prezzi[t], dal, h) for t in c.loc[(c["gruppo"] == x["gruppo"]) & c["voto"].notna(), "ticker"] if t in prezzi]
            pari = pd.Series([p for p in pari if p is not None], dtype=float)
            if len(pari) >= 20:
                media = pari.clip(*pari.quantile([0.01, 0.99])).mean()
                e["consegne"][k] = {"rendimento": round(mio * 100, 2), "gruppo": round(media * 100, 2), "eccesso": round((mio - media) * 100, 2)}
    return e


# ---------------------------------------------------------------- rete (solo Actions pubbliche)

def _riprova(f, volte: int = 4):  # pragma: no cover - rete
    for i in range(volte):
        try:
            return f()
        except Exception:  # noqa: BLE001 - Yahoo rifiuta a raffiche
            if i == volte - 1:
                raise
            time.sleep(2 * 3 ** i)


def _pagine(condizioni: list) -> list[dict]:  # pragma: no cover - rete
    import yfinance as yf
    from yfinance import EquityQuery as Q

    out, da = [], 0
    while True:
        r = _riprova(lambda: yf.screen(Q("and", condizioni), size=250, offset=da, sortField="intradaymarketcap", sortAsc=False))
        out += r.get("quotes") or []
        da += 250  # si va avanti fino al totale dichiarato: una pagina può arrivare corta
        if da >= (r.get("total") or 0):
            return out


def _materie(oggi: date) -> tuple[dict[str, str], dict[str, float]]:  # pragma: no cover - rete
    """Ticker → industria legata a una materia prima, e di quanto ogni materia prima sta sopra la sua media.

    È solo un avviso: se la fonte non risponde la classifica esce lo stesso e `materie` in `ultimo.json` resta vuoto."""
    import yfinance as yf
    from yfinance import EquityQuery as Q

    borse = [b for bb in BORSE.values() for b in bb]
    try:
        industrie = {x["symbol"]: i for i in INDUSTRIE
                     for x in _pagine([Q("eq", ["industry", i]), Q("gte", ["intradaymarketcap", 4e7]), Q("is-in", ["exchange", *borse])])}
        p = yf.download(list(MATERIE.values()), period="5y", auto_adjust=True, progress=False)["Close"]
        p.index = pd.to_datetime(p.index).tz_localize(None)
        return industrie, scarti_materie(p, oggi)
    except Exception as e:  # noqa: BLE001 - un avviso mancante non ferma il setaccio
        print(f"::warning::avviso sulle materie prime non disponibile: {e}", flush=True)
        return {}, {}


def _quote() -> list[dict]:  # pragma: no cover - rete
    from yfinance import EquityQuery as Q

    out = []
    for regione, borse in BORSE.items():
        for settore in SETTORI:
            condizioni = [Q("eq", ["region", regione]), Q("eq", ["sector", settore]), Q("gte", ["intradaymarketcap", 4e7]),
                          Q("is-in", ["exchange", *borse])]
            out += [x | {"_regione": regione, "_settore": settore} for x in _pagine(condizioni)]
    return out


def _cambi(valute: set[str]) -> pd.DataFrame:  # pragma: no cover - rete
    """Euro per unità di valuta, giorno per giorno."""
    import yfinance as yf

    from .backtest import cambio_yahoo

    altre = sorted(v for v in valute if v and v != "EUR")
    d = yf.download([f"{v}EUR=X" for v in altre], period="2y", auto_adjust=True, progress=False)
    c = pd.DataFrame({v: cambio_yahoo(f"{v}EUR=X", d.xs(f"{v}EUR=X", axis=1, level=1), in_corso=True)["Close"] for v in altre})
    return c.assign(EUR=1.0).ffill()


def da_rileggere(uni: list[dict], archivio: dict, oggi: date) -> list[str]:
    """Chi va letto stanotte: prima chi manca, poi chi ha appena pubblicato i conti, poi i letti da più di due settimane.

    I bilanci cambiano ogni tre mesi: rileggerli tutti ogni notte fa scattare il limite di Yahoo (prova del 26/12)."""
    manca, conti, vecchi = [], [], []
    for r in uni:
        v = archivio.get(r["ticker"])
        if not v or v.get("tipi") != len(TIPI):  # letto quando si chiedevano meno voci
            manca.append(r["ticker"])
            continue
        eta = (oggi - date.fromisoformat(v["letto"])).days
        dopo = r.get("conti") and 0 <= (oggi - date.fromisoformat(r["conti"])).days <= 15
        if dopo and eta >= 3:
            conti.append(r["ticker"])
        elif eta > RILETTURA_GIORNI:
            vecchi.append((v["letto"], r["ticker"]))
    return manca + conti + [t for _, t in sorted(vecchi)]


def _bilanci(ticker: list[str], archivio: dict, oggi: date) -> dict:  # pragma: no cover - rete
    """Aggiorna `archivio` (ticker → {letto, voci}) entro TEMPO_BILANCI_S. Se Yahoo rifiuta, si fermano tutti e poi si riprende."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock

    from yfinance.data import YfData
    from yfinance.exceptions import YFRateLimitError
    d, inizio, fine, lucchetto = YfData(), time.time(), int(time.time()), Lock()
    stato = {"via": 0.0, "pausa": 20.0, "rifiuti": 0}

    def uno(t: str) -> None:
        u = (f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{t}?symbol={t}&type={','.join(TIPI)}"
             f"&period1={fine - 4 * 366 * 86400}&period2={fine}")
        for _ in range(6):
            time.sleep(max(0.0, stato["via"] - time.time()))
            if time.time() - inizio > TEMPO_BILANCI_S:
                return
            try:
                b = leggi_bilancio(d.get(u, timeout=15).json())
            except YFRateLimitError:
                with lucchetto:
                    if time.time() >= stato["via"]:  # il primo che se ne accorge ferma tutti, ogni volta più a lungo
                        stato["via"], stato["pausa"] = time.time() + stato["pausa"], min(stato["pausa"] * 1.5, 120.0)
                        stato["rifiuti"] += 1
                continue
            except Exception:  # noqa: BLE001 - un titolo che manca non ferma gli altri
                return
            archivio[t] = {"letto": oggi.isoformat(), "tipi": len(TIPI), "voci": b}
            return

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(uno, ticker))
    print(f"bilanci: {len(ticker)} da leggere, {stato['rifiuti']} pause per il limite di Yahoo", flush=True)
    return archivio


def leggi_bilancio(risposta: dict) -> dict:
    """La risposta di Yahoo ridotta a voce → {data: valore}, più la valuta dei conti."""
    out: dict = {}
    for x in (risposta.get("timeseries") or {}).get("result") or []:
        tipo = ((x.get("meta") or {}).get("type") or [None])[0]
        for v in x.get(tipo) or []:
            n = _n(((v or {}).get("reportedValue") or {}).get("raw"))
            if n is not None:
                out.setdefault(tipo, {})[v["asOfDate"]] = n
                out["valuta"] = v.get("currencyCode") or out.get("valuta")
    return out


def _prezzi(ticker: list[str]) -> pd.DataFrame:  # pragma: no cover - rete
    import yfinance as yf

    def giro(tt: list[str]) -> list[pd.DataFrame]:
        return [yf.download(tt[i:i + 300], period="2y", auto_adjust=True, progress=False, threads=True)["Close"] for i in range(0, len(tt), 300)]

    p = pd.concat(giro(ticker), axis=1)
    p = p.loc[:, ~p.columns.duplicated()]
    mancano = [t for t in ticker if t not in p or p[t].notna().sum() == 0]
    if mancano:
        time.sleep(20)
        secondo = pd.concat(giro(mancano), axis=1)
        p = pd.concat([p.drop(columns=[t for t in mancano if t in p]), secondo], axis=1)
    p.index = pd.to_datetime(p.index).tz_localize(None)
    return p.sort_index().dropna(axis=1, how="all")


# ---------------------------------------------------------------- corsa

def seduta(ora: datetime) -> date:
    """Il giorno di borsa appena finito. GitHub ritarda le corse di ore: quella di lunedì notte parte spesso all'alba di martedì (UTC)."""
    return (ora.astimezone(timezone.utc) - timedelta(hours=12)).date()


def _json(f: Path, vuoto):
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else vuoto


def _scrivi(f: Path, d) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def righe_complete(uni: list[dict], bilanci: dict, prezzi: pd.DataFrame, cambi: dict[str, float], oggi: date) -> list[dict]:
    out = []
    for r in uni:
        b = bilanci.get(r["ticker"]) or {}
        m, a1 = misure(b, r["cap_eur"], cambi.get(b.get("valuta")), oggi)
        p, a2 = misure_prezzo(prezzi[r["ticker"]], oggi) if r["ticker"] in prezzi else ({}, ["senza prezzi"])
        out.append(r | m | p | {"avvisi": "; ".join(a1 + a2)})
    return out


def corri(radice: Path, oggi: date | None = None) -> int:  # pragma: no cover - rete
    oggi, cart = oggi or seduta(datetime.now(timezone.utc)), radice / CARTELLA
    t0 = time.time()
    quote = _quote()
    industrie, materie = _materie(oggi)  # subito: dopo i prezzi il permesso di Yahoo per lo screener è scaduto (401 il 29 e 30/12)
    print(f"{len(industrie)} titoli legati a materie prime, scarti dalla media {materie}", flush=True)
    storia_cambi = _cambi({unita(q.get("currency"))[0] for q in quote} | {q.get("financialCurrency") for q in quote if q["_regione"] != "us"} & VALUTE_EUROPA)
    cambi = {v: float(x) for v, x in storia_cambi.iloc[-1].items() if x == x}
    uni, scarti = universo(quote, cambi)
    print(f"{len(quote)} quotazioni, {len(uni)} società, {time.time() - t0:.0f} s", flush=True)
    consegne = _json(cart / "consegne.json", [])
    coorti = {f.name[:10]: pd.read_csv(f) for f in sorted((cart / "coorti").glob("*.csv.gz"))}
    valute = {x: v for c in coorti.values() for x, v in zip(c["ticker"], c["valuta"])} | {r["ticker"]: r["valuta"] for r in consegne}
    valute |= {r["ticker"]: r["valuta"] for r in uni}
    f_archivio = radice / ARCHIVIO
    archivio = json.loads(gzip.decompress(f_archivio.read_bytes())) if f_archivio.is_file() else {}
    _bilanci(da_rileggere(uni, archivio, oggi), archivio, oggi)
    f_archivio.parent.mkdir(parents=True, exist_ok=True)
    f_archivio.write_bytes(gzip.compress(json.dumps(archivio).encode()))
    bilanci = {r["ticker"]: archivio[r["ticker"]]["voci"] for r in uni if (archivio.get(r["ticker"]) or {}).get("voci")}
    print(f"{len(bilanci)} bilanci, {time.time() - t0:.0f} s", flush=True)
    locali = _prezzi(sorted(valute))
    print(f"{locali.shape[1]} serie di prezzi, {time.time() - t0:.0f} s", flush=True)
    d = classifica([r | segnali(r, bilanci.get(r["ticker"]) or {}, industrie.get(r["ticker"]), materie, oggi)
                    for r in righe_complete(uni, bilanci, locali, cambi, oggi)])
    classificati = int(d["voto"].notna().sum()) if not d.empty else 0
    coperte, mancanti = copertura(d)
    rotto = len(uni) < MINIMO_UNIVERSO or classificati < MINIMO_CLASSIFICATI or bool(mancanti)
    nuovi = [] if rotto else scegli(d, consegne, oggi)
    if any(c["data"] == oggi.isoformat() for c in consegne):
        nuovi = [c for c in consegne if c["data"] == oggi.isoformat()]  # seconda corsa dello stesso giorno: la scelta non cambia
    elif not rotto:
        consegne += nuovi
    if not rotto and not any(g[:7] == oggi.isoformat()[:7] for g in coorti):
        c = d[["ticker", "nome", "gruppo", "settore", "valuta", "prezzo", "cap_eur", "voto", "avvisi", *SEGNALI]].assign(versione=VERSIONE)
        (cart / "coorti").mkdir(parents=True, exist_ok=True)
        c.round({"cap_eur": 0, "voto": 4}).to_csv(cart / "coorti" / f"{oggi.isoformat()}.csv.gz", index=False)
        coorti[oggi.isoformat()] = c
    fx = storia_cambi.copy()
    fx.index = pd.to_datetime(fx.index).tz_localize(None)
    fx = fx.reindex(locali.index.union(fx.index)).ffill().reindex(locali.index)
    in_euro = pd.DataFrame({t: locali[t] * fx[valute[t]] for t in locali if valute.get(t) in fx})
    esiti = aggiorna_esiti(_json(cart / "esiti.json", {}), coorti, consegne, in_euro)
    gruppi = {}
    for g, x in d.groupby("gruppo"):
        v = x[x["voto"].notna()]
        gruppi[g] = {"societa": len(x), "classificate": len(v), "primi": [scheda(r) for r in v.head(40).to_dict("records")],
                     "ultimi": [scheda(r) for r in v.tail(40).to_dict("records")]}
    _scrivi(cart / "ultimo.json", {
        "data": oggi.isoformat(), "generato": datetime.now(timezone.utc).isoformat(timespec="seconds"), "versione": VERSIONE,
        "fonte": "Yahoo Finance", "quotazioni": len(quote), "societa": len(uni), "con_bilancio": len(bilanci), "classificate": classificati,
        "rotto": rotto, "copertura": coperte, "misure_mancanti": mancanti, "materie": materie, "scarti": scarti, "avvisi": d["avvisi"][d["avvisi"] != ""].value_counts().head(10).to_dict() if not d.empty else {},
        "consegne": nuovi, "gruppi": gruppi, "secondi": round(time.time() - t0)})
    _scrivi(cart / "consegne.json", consegne)
    _scrivi(cart / "esiti.json", esiti)
    if oggi.weekday() == 4 or not (cart / "tutti.csv.gz").is_file():
        d.round(4).to_csv(cart / "tutti.csv.gz", index=False)
    print(f"{classificati} classificate, {len(nuovi)} consegne, {time.time() - t0:.0f} s; misure mancanti {mancanti}; scarti {scarti}")
    return 3 if rotto else 0


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - riga di comando
    p = argparse.ArgumentParser(prog="python -m desk.setaccio")
    p.add_argument("azione", choices=["corri"])
    p.parse_args(argv)
    return corri(Path.cwd())


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
