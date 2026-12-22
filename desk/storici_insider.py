"""Archivio storico degli acquisti degli insider (SEC, «Insider Transactions Data Sets» della DERA, gratuiti).

La SEC pubblica ogni trimestre, dal 2006, un archivio zip con tutti i Form 3/4/5. Da qui teniamo solo gli acquisti
sul mercato (codice di transazione P) con la data di **deposito** (point-in-time: è il giorno in cui il mercato lo
vede): `dati/storici/insider_acquisti.csv.gz` con colonne data, ticker, insider (CIK della persona), valore.

Il file si costruisce una volta e poi si aggiorna ogni trimestre (workflow `storici.yml`); il backtest lo legge da
disco. Limite dichiarato: l'archivio esce dopo la fine del trimestre, quindi l'ultimo trimestre manca finché la SEC
non lo pubblica (nel paper trading serve il sensore giornaliero dei Form 4 di `desk alternativi`).
"""

from __future__ import annotations

import gzip
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{anno}q{trimestre}_form345.zip"
# Il 13/12/2026 l'indirizzo fisso dava HTTPError per 2026q2 e 2026q3: si leggono prima i link della pagina della SEC,
# poi l'indirizzo fisso e quelli di riserva (come `desk vendite-insider`).
PAGINE = ("https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets",)
PRIMO = (2006, 1)
FILE = "insider_acquisti.csv.gz"
FATTI = "insider_trimestri.json"


def _tsv(z: zipfile.ZipFile, nome: str, colonne: list[str]) -> pd.DataFrame:
    trovato = next(n for n in z.namelist() if n.upper().endswith(nome.upper()))
    with z.open(trovato) as f:
        df = pd.read_csv(f, sep="\t", dtype=str, usecols=lambda c: c.upper() in colonne, on_bad_lines="skip",
                         encoding_errors="replace")
    df.columns = [c.upper() for c in df.columns]
    return df


def acquisti_da_zip(dati: bytes) -> pd.DataFrame:
    """Archivio di un trimestre → acquisti sul mercato (data di deposito, ticker, insider, valore)."""
    z = zipfile.ZipFile(io.BytesIO(dati))
    sub = _tsv(z, "SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "ISSUERTRADINGSYMBOL"])
    own = _tsv(z, "REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK"])
    tr = _tsv(z, "NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE"])
    tr = tr[tr["TRANS_CODE"].str.strip().str.upper() == "P"].copy()
    tr["VALORE"] = pd.to_numeric(tr["TRANS_SHARES"], errors="coerce") * pd.to_numeric(
        tr["TRANS_PRICEPERSHARE"], errors="coerce")
    tr = tr.groupby("ACCESSION_NUMBER", as_index=False)["VALORE"].sum()
    df = tr.merge(sub, on="ACCESSION_NUMBER").merge(own.drop_duplicates("ACCESSION_NUMBER"), on="ACCESSION_NUMBER")
    df["data"] = pd.to_datetime(df["FILING_DATE"], format="mixed", dayfirst=True, errors="coerce")
    df["ticker"] = df["ISSUERTRADINGSYMBOL"].fillna("").str.strip().str.upper()
    df = df[(df["ticker"] != "") & (df["ticker"] != "NONE") & df["data"].notna()]
    out = df.rename(columns={"RPTOWNERCIK": "insider", "VALORE": "valore"})[["data", "ticker", "insider", "valore"]]
    return out.groupby(["data", "ticker", "insider"], as_index=False)["valore"].sum()


def trimestri(fino: date) -> list[tuple[int, int]]:
    """Trimestri chiusi dal 2006 a quello prima di `fino`."""
    fuori, (a, q) = [], PRIMO
    ultimo = (fino.year, (fino.month - 1) // 3 + 1)
    while (a, q) < ultimo:
        fuori.append((a, q))
        a, q = (a + 1, 1) if q == 4 else (a, q + 1)
    return fuori


def aggiorna(cartella: Path, scarica, oggi: date | None = None) -> dict:
    """Scarica i trimestri che mancano e riscrive l'archivio. `scarica(url) -> bytes`."""
    cartella.mkdir(parents=True, exist_ok=True)
    percorso, fatti_p = cartella / FILE, cartella / FATTI
    fatti = json.loads(fatti_p.read_text()) if fatti_p.is_file() else {"fatti": [], "mancanti": []}
    vecchi = pd.read_csv(percorso, parse_dates=["data"], dtype={"insider": str}) if percorso.is_file() else None
    nuovi, mancanti = [], []
    from .vendite_insider import RISERVE, collegamenti

    elenco: dict[str, str] = {}
    for pagina in PAGINE:
        try:
            elenco.update(collegamenti(scarica(pagina).decode("utf-8", "replace")))
        except Exception:  # noqa: BLE001 - senza pagina restano gli indirizzi fissi
            pass
    for a, q in trimestri(oggi or date.today()):
        chiave = f"{a}q{q}"
        if chiave in fatti["fatti"]:
            continue
        candidati = ([elenco[chiave]] if chiave in elenco else []) + [URL.format(anno=a, trimestre=q)] + [
            r.format(nome=chiave) for r in RISERVE]
        errore = None
        for url in dict.fromkeys(candidati):
            try:
                nuovi.append(acquisti_da_zip(scarica(url)))
                fatti["fatti"].append(chiave)
                errore = None
                break
            except Exception as e:  # noqa: BLE001 - un trimestre che manca non ferma gli altri
                errore = e
        if errore is not None:
            mancanti.append(f"{chiave}: {type(errore).__name__}")
    parti = ([vecchi] if vecchi is not None else []) + nuovi
    if parti:
        tutto = pd.concat(parti).drop_duplicates(["data", "ticker", "insider"]).sort_values(["data", "ticker"])
        with gzip.open(percorso, "wt", encoding="utf-8") as f:
            tutto.to_csv(f, index=False, date_format="%Y-%m-%d")
    fatti["mancanti"] = mancanti
    fatti["fino_al"] = max(fatti["fatti"]) if fatti["fatti"] else None
    fatti_p.write_text(json.dumps(fatti, indent=1, sort_keys=True))
    return fatti


def leggi(cartella: Path) -> tuple[pd.DataFrame, pd.Timestamp]:
    """(acquisti, ultimo giorno coperto dall'archivio)."""
    df = pd.read_csv(cartella / FILE, parse_dates=["data"], dtype={"insider": str})
    fatti = json.loads((cartella / FATTI).read_text())
    a, q = fatti["fino_al"].split("q")
    fine = pd.Timestamp(int(a), int(q) * 3, 1) + pd.offsets.MonthEnd(0)
    return df, fine


def opportunisti(df: pd.DataFrame) -> pd.DataFrame:
    """Solo gli acquisti «opportunistici» (Cohen, Malloy e Pomorski, JF 2012): l'insider ha comprato in ciascuno dei 3
    anni precedenti (quindi è classificabile) ma non sempre nello stesso mese di calendario. Chi compra ogni anno nello
    stesso mese è «di routine» e non porta informazione; chi non ha 3 anni di storia resta fuori."""
    if df.empty:
        return df
    d = df.assign(anno=df["data"].dt.year, mese=df["data"].dt.month)
    anni = set(zip(d["insider"], d["anno"]))
    mesi = set(zip(d["insider"], d["anno"], d["mese"]))
    tieni = []
    for ins, a, m in zip(d["insider"], d["anno"], d["mese"]):
        classificabile = all((ins, a - k) in anni for k in (1, 2, 3))
        routine = all((ins, a - k, m) in mesi for k in (1, 2, 3))
        tieni.append(classificabile and not routine)
    return df[np.array(tieni, dtype=bool)]


def serie_insider(df: pd.DataFrame, fine: pd.Timestamp, ticker: str, giorni: int = 30) -> pd.Series:
    """Numero di insider diversi che hanno comprato sul mercato negli ultimi `giorni` giorni di calendario (per data
    di deposito), utilizzabile dal giorno lavorativo dopo. `ticker` = MERCATO conta le coppie (titolo, insider) di
    tutto il mercato. Dopo `fine` (archivio non ancora uscito) la serie è vuota."""
    sel = df if ticker == "MERCATO" else df[df["ticker"] == ticker]
    giorni_idx = pd.bdate_range("2006-01-02", fine)
    if sel.empty:
        return pd.Series(0.0, index=giorni_idx)
    chiavi = sel["ticker"] + "|" + sel["insider"]
    eventi = pd.DataFrame({"data": sel["data"].to_numpy(), "chiave": chiavi.to_numpy()})
    ultimi = eventi.groupby(["chiave", "data"]).size().reset_index()[["chiave", "data"]]
    giorni_cal = pd.date_range(giorni_idx[0], fine)
    if ticker == "MERCATO":  # mercato intero: depositi distinti per giorno, sommati sulla finestra (approssima)
        finestra = ultimi.groupby("data").size().reindex(giorni_cal).fillna(0).rolling(f"{giorni}D").sum()
    else:  # un titolo: insider distinti con un deposito nei `giorni` precedenti (inclusi)
        pivot = ultimi.assign(v=1.0).pivot_table(index="data", columns="chiave", values="v", aggfunc="max")
        finestra = pivot.reindex(giorni_cal).fillna(0).rolling(f"{giorni}D").max().sum(axis=1)
    conta = finestra.reindex(giorni_idx).fillna(0)
    return conta.shift(1).fillna(0)
