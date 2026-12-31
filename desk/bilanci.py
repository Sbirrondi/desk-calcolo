"""Prospetti di bilancio dei titoli dell'elenco pubblico (B-266): il ricambio dell'Hub quando Yahoo non risponde.

`raccogli` gira nel repo pubblico dentro `desk mattino-pubblico`: conto economico, stato patrimoniale e flussi di cassa,
annuali e trimestrali, più la crescita attesa dei ricavi. I conti cambiano ogni tre mesi, quindi ogni mattina si
rileggono solo i titoli mai raccolti e i più vecchi, entro un tetto di titoli e di tempo. Un file per titolo, riscritto
solo se i numeri cambiano; `indice.json` dice quando ogni titolo è stato letto l'ultima volta e l'impronta dei suoi dati.
`importa` (repo privato) scarica solo i titoli con un'impronta diversa dalla propria.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

from .config import Config

PROSPETTI = {"income": "income_stmt", "balance": "balance_sheet", "cashflow": "cashflow",
             "q_income": "quarterly_income_stmt", "q_balance": "quarterly_balance_sheet",
             "q_cashflow": "quarterly_cashflow"}
# Le voci che le pagine dell'Hub leggono (un test controlla che non ne manchi nessuna).
VOCI = (
    "Total Revenue", "Operating Revenue", "Cost Of Revenue", "Gross Profit", "Research And Development",
    "Selling General And Administration", "Operating Expense", "Operating Income", "EBIT", "EBITDA", "Normalized EBITDA",
    "Reconciled Depreciation", "Interest Income", "Interest Expense", "Interest Expense Non Operating", "Pretax Income",
    "Tax Provision", "Net Income", "Net Income Common Stockholders", "Diluted EPS", "Basic EPS",
    "Diluted Average Shares", "Basic Average Shares",
    "Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments", "Accounts Receivable", "Receivables",
    "Inventory", "Current Assets", "Net PPE", "Goodwill And Other Intangible Assets", "Total Non Current Assets",
    "Total Assets", "Accounts Payable", "Payables", "Current Debt", "Current Liabilities", "Long Term Debt",
    "Total Non Current Liabilities Net Minority Interest", "Total Liabilities Net Minority Interest", "Total Liabilities",
    "Retained Earnings", "Minority Interest", "Stockholders Equity", "Common Stock Equity", "Total Debt", "Net Debt",
    "Working Capital", "Invested Capital", "Ordinary Shares Number", "Share Issued",
    "Net Income From Continuing Operations", "Depreciation And Amortization", "Depreciation Amortization Depletion",
    "Stock Based Compensation", "Change In Working Capital", "Operating Cash Flow", "Capital Expenditure",
    "Purchase Of Business", "Net Investment Purchase And Sale", "Investing Cash Flow", "Cash Dividends Paid",
    "Common Stock Dividend Paid", "Repurchase Of Capital Stock", "Common Stock Payments",
    "Net Issuance Payments Of Debt", "Financing Cash Flow", "Changes In Cash", "Free Cash Flow",
)
AL_GIORNO = 60          # titoli già raccolti riletti ogni mattina: con circa 230 titoli il giro dura quattro giorni
VUOTI_GIORNI = 30       # chi non ha prospetti (ETF, indici) si riprova una volta al mese
TEMPO_S = 480           # il giro del mattino ha 30 minuti in tutto e il resto ne usa circa 10
SCARTO_RICAVI = 0.03    # oltre, «Operating Revenue» non sostituisce «Total Revenue» (vedi `con_ricavi`)
_NOME = re.compile(r"[A-Z0-9][A-Z0-9.\-]*")


def _numero(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return int(f) if f.is_integer() else round(f, 6)


def estrai(dati: dict) -> dict:
    """Le tabelle di Yahoo ridotte alle voci usate (funzione pura). Un numero che manca resta None, mai zero."""
    prospetti = {}
    for nome in PROSPETTI:
        df = dati.get(nome)
        if not isinstance(df, pd.DataFrame) or df.empty:
            continue
        colonne = sorted(df.columns)
        voci = {v: [_numero(df.at[v, c]) for c in colonne] for v in VOCI if v in df.index}
        voci = {v: n for v, n in voci.items() if any(x is not None for x in n)}
        if voci:
            prospetti[nome] = {"date": [str(pd.Timestamp(c).date()) for c in colonne], "voci": voci}
    out: dict = {"prospetti": prospetti}
    stime = dati.get("rev_est")
    if isinstance(stime, pd.DataFrame) and "growth" in stime.columns:
        attesa = {k: _numero(stime.at[k, "growth"]) for k in ("0y", "+1y") if k in stime.index}
        out["crescita_attesa"] = {k: v for k, v in attesa.items() if v is not None}
    return out


def _yahoo(ticker: str) -> dict:  # pragma: no cover - rete
    import yfinance as yf

    t = yf.Ticker(ticker)
    out = {nome: getattr(t, campo) for nome, campo in PROSPETTI.items()}
    try:
        out["rev_est"] = t.revenue_estimate
    except Exception:  # noqa: BLE001 - le stime sono un di più
        out["rev_est"] = None
    return out


def _indice(cartella_dati: Path) -> dict:
    try:
        d = json.loads((cartella_dati / "bilanci" / "indice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {**d, "titoli": d.get("titoli") or {}, "vuoti": d.get("vuoti") or {}}


def _scrivi_indice(cartella_dati: Path, indice: dict) -> None:
    f = cartella_dati / "bilanci" / "indice.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(indice, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")


def raccogli(config: Config, oggi: date | None = None, simboli: list[str] | None = None,
             scarica: Callable[[str], dict] = _yahoo, massimo: int = AL_GIORNO, tempo_s: float = TEMPO_S,
             orologio: Callable[[], float] = time.monotonic) -> dict:
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli
    from .stime import titoli

    oggi, inizio = oggi or date.today(), orologio()
    elenco = [t for t in titoli(simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI))
              if _NOME.fullmatch(t)]
    prima = _indice(config.cartella_dati)
    letti = {t: v for t, v in prima["titoli"].items() if t in elenco}
    vuoti = {t: v for t, v in prima["vuoti"].items() if t in elenco}
    visto = {**vuoti, **{t: v["raccolto"] for t, v in letti.items()}}
    mancanti = [t for t in elenco if t not in visto]
    limite = {t: (oggi - timedelta(days=VUOTI_GIORNI) if t in vuoti else oggi).isoformat() for t in visto}
    vecchi = sorted((t for t in visto if visto[t] < limite[t]), key=lambda t: (visto[t], t))
    errori, fatti = {}, 0
    for t in mancanti + vecchi[:massimo]:
        if orologio() - inizio > tempo_s:
            break
        try:
            dati = estrai(scarica(t))
        except Exception as e:  # noqa: BLE001 - la fonte gratuita a volte fallisce: restano i conti di prima
            errori[t] = f"{type(e).__name__}: {e}"[:200]
            continue
        if not dati["prospetti"]:
            if t in letti:
                errori[t] = "nessun prospetto"
            else:
                vuoti[t], fatti = oggi.isoformat(), fatti + 1
            continue
        testo = json.dumps({"ticker": t, "fonte": "Yahoo Finance", **dati}, ensure_ascii=False, separators=(",", ":"),
                           allow_nan=False)
        impronta = hashlib.sha256(testo.encode()).hexdigest()[:16]
        f = config.cartella_dati / "bilanci" / f"{t}.json"
        if letti.get(t, {}).get("impronta") != impronta or not f.is_file():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(testo, encoding="utf-8")
        letti[t] = {"raccolto": oggi.isoformat(), "impronta": impronta}
        vuoti.pop(t, None)
        fatti += 1
    if errori and not fatti:
        raise ValueError(f"nessun bilancio scaricato ({len(errori)} errori, es. {next(iter(errori.values()))})")
    esito = {"data": oggi.isoformat(), "fonte": "Yahoo Finance", "titoli": letti, "vuoti": vuoti, "errori": errori}
    _scrivi_indice(config.cartella_dati, esito)
    return esito


def _tieni_ricavi(prima: dict, nuovo: dict) -> bool:
    """Rimette nei conti nuovi i «Total Revenue» già raccolti che Yahoo ha smesso di dare (26/12/2026); True se ne ha rimessi.

    Solo per la stessa data di bilancio e se i ricavi operativi non sono cambiati: un conto rivisto non eredita il numero vecchio."""
    rimessi = False
    for nome in ("income", "q_income"):
        a, b = ((d.get("prospetti") or {}).get(nome) or {} for d in (prima, nuovo))
        va, vb = a.get("voci") or {}, b.get("voci") or {}
        if not va.get("Total Revenue") or not vb:
            continue
        vuota = [None] * len(b["date"])
        noti = dict(zip(a["date"], zip(va["Total Revenue"], va.get("Operating Revenue") or [None] * len(a["date"]))))
        ricavi = list(vb.get("Total Revenue") or vuota)
        for i, (giorno, operativi) in enumerate(zip(b["date"], vb.get("Operating Revenue") or vuota)):
            totale, operativi_prima = noti.get(giorno, (None, None))
            if ricavi[i] is None and totale is not None and operativi == operativi_prima:
                ricavi[i], rimessi = totale, True
        if any(x is not None for x in ricavi):
            vb["Total Revenue"] = ricavi
    return rimessi


def con_ricavi(df: pd.DataFrame) -> pd.DataFrame:
    """Un conto economico con «Total Revenue» completato dove Yahoo lo lascia vuoto.

    Prima la somma di utile lordo e costo del venduto, che è il totale per definizione; poi «Operating Revenue», solo se in
    almeno una data si conoscono entrambi e coincidono sempre: per Société Générale il secondo è il doppio dei ricavi veri,
    per Philip Morris comprende le accise ed è due volte e mezzo. Altrimenti il ricavo resta vuoto: meglio che sbagliato."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        return df

    def riga(voce):
        return pd.to_numeric(df.loc[voce], errors="coerce") if voce in df.index else pd.Series(math.nan, index=df.columns)

    totale, operativi = riga("Total Revenue"), riga("Operating Revenue")
    if totale.notna().all():
        return df
    somma = riga("Gross Profit") + riga("Cost Of Revenue")
    pieno = totale.fillna(somma.where(somma > 0))       # zero nelle holding (Exor) vuol dire voce non usata, non ricavi zero
    scarto = (operativi / pieno.where(pieno != 0) - 1).abs().dropna()
    if len(scarto) and (scarto <= SCARTO_RICAVI).all():
        pieno = pieno.fillna(operativi)
    if pieno.isna().all() or pieno.equals(totale):
        return df
    df = df.copy()
    df.loc["Total Revenue"] = pieno
    return df


def importa(config: Config, base: str, http: Callable[[str], bytes]) -> list[str]:
    """Riporta dal repo pubblico i titoli cambiati. Chi non arriva tiene i conti di prima e si richiede domani."""
    remoto = json.loads(http(base + "dati/bilanci/indice.json").decode("utf-8"))
    miei = _indice(config.cartella_dati)["titoli"]
    nuovi, scaricati = {}, []
    for t, v in sorted((remoto.get("titoli") or {}).items()):
        if not _NOME.fullmatch(t):
            continue
        f = config.cartella_dati / "bilanci" / f"{t}.json"
        if miei.get(t, {}).get("impronta") != v["impronta"] or not f.is_file():
            try:
                corpo = http(f"{base}dati/bilanci/{t}.json")
                nuovo = json.loads(corpo)
            except (OSError, ValueError):
                if t in miei:
                    nuovi[t] = miei[t]
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            try:
                prima = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                prima = {}
            if _tieni_ricavi(prima, nuovo):
                corpo = json.dumps(nuovo, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
            f.write_bytes(corpo)
            scaricati.append(t)
        nuovi[t] = v
    _scrivi_indice(config.cartella_dati, {"data": remoto.get("data"), "fonte": remoto.get("fonte"), "titoli": nuovi})
    return scaricati


def leggi(cartella_dati: Path, ticker: str) -> dict | None:
    """I prospetti di un titolo come li dà yfinance, più `raccolto`; None se non sono mai stati raccolti."""
    if not _NOME.fullmatch(ticker or ""):
        return None
    try:
        d = json.loads((Path(cartella_dati) / "bilanci" / f"{ticker}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out: dict = {"raccolto": (_indice(Path(cartella_dati))["titoli"].get(ticker) or {}).get("raccolto")}
    for nome in PROSPETTI:
        p = (d.get("prospetti") or {}).get(nome)
        out[nome] = pd.DataFrame.from_dict(p["voci"], orient="index", columns=pd.to_datetime(p["date"]), dtype=float) \
            if p else pd.DataFrame()
    for nome in ("income", "q_income"):
        out[nome] = con_ricavi(out[nome])
    attesa = d.get("crescita_attesa") or {}
    out["rev_est"] = pd.DataFrame({"growth": attesa}) if attesa else None
    return out
