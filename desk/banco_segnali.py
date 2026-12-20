"""Segnali giornalieri del banco. Solo il job di preparazione accede alle fonti."""

from __future__ import annotations

import os
import re
from datetime import date
from http.client import HTTPException
from pathlib import Path

import numpy as np
import pandas as pd

from . import banco_dati as dati
from . import fonti_quant as fq

AZIONI = dati.AZIONI
TASSI = {
    "EURUSD=X": ["fred:IR3TIB01EZM156N", "fred:IR3TIB01USM156N"],
    "GBPUSD=X": ["fred:IR3TIB01GBM156N", "fred:IR3TIB01USM156N"],
}
_LOCALI = {
    "riunioni:FOMC": "Calendario FOMC del desk",
    **{f"insider:{t}": "SEC Form 4, archivio del desk" for t in AZIONI},
}
_ESTERNI = {
    "fred:DTB3": "FRED, Treasury bill a tre mesi",
    **{f"sue:{t}": "SEC companyfacts" for t in AZIONI},
    **{t: "FRED" for coppia in TASSI.values() for t in coppia},
}
_ERRORI = (OSError, EOFError, HTTPException, ValueError, KeyError, IndexError, TypeError, RuntimeError)


def _serie(file: Path) -> dict[str, pd.Series]:
    tabella = dati.leggi_csv(file)
    return {k: s.dropna() for k, s in tabella.items()}


def leggi(dest: Path) -> dict[str, pd.Series]:
    """Rilegge solo il file distribuito ai runner, senza riempire i buchi."""
    return _serie(dest / "segnali.csv")


def tabella_dtb3(testo: str) -> pd.Series:
    """La tabella ufficiale FRED resta leggibile anche se il CSV risponde 403."""
    righe = re.findall(r"^\s*#(\d{4}-\d\d-\d\d)\|\s*(-?\d+(?:\.\d+)?)\s*$", testo, re.M)
    if "DTB3" not in testo or not righe:
        raise ValueError("Tabella FRED DTB3 assente")
    csv = "observation_date,DTB3\n" + "\n".join(f"{d},{t}" for d, t in righe)
    return fq.serie_fred_da_csv(csv, ritardo_giorni=2)


def _carica(chiave: str) -> pd.Series:
    avvisi = len(fq.AVVISI)
    try:
        serie = fq.storico_segnale(chiave)
    except _ERRORI:
        if chiave != "fred:DTB3":
            raise
        serie = tabella_dtb3(fq._scarica("https://fred.stlouisfed.org/data/DTB3").decode())
    if chiave.startswith("sue:"):
        # In caso di errore il backtest restituisce zeri per non accorciare
        # il paniere. Qui la cella deve risultare senza dati.
        if len(fq.AVVISI) != avvisi:
            raise ValueError("Utili indisponibili")
        # Il deposito può seguire la chiusura. Form 4 e FRED incorporano
        # già il ritardo nelle rispettive funzioni del desk.
        serie = serie.shift(freq=pd.offsets.BDay(1))
    return serie


def prepara(dest: Path, cache: Path, oggi: date, *, offline: bool = False) -> dict:
    """Usa le fonti locali e conserva per la giornata i soli download riusciti."""
    file = cache / oggi.isoformat() / "segnali.csv.gz"
    try:
        salvati = _serie(file)
    except _ERRORI:
        salvati = {}
    segnali, info = {}, {}
    for chiave, fonte in (_LOCALI | _ESTERNI).items():
        meta = info[chiave] = {"fonte": fonte}
        if chiave in _ESTERNI and chiave not in salvati:
            if offline:
                meta["errore"] = "Fonte esterna assente in modalità offline."
                continue
            if chiave.startswith("sue:") and not os.getenv("SEC_USER_AGENT", "").strip():
                meta["errore"] = "SEC_USER_AGENT assente."
                continue
        try:
            s = salvati[chiave] if chiave in _ESTERNI and chiave in salvati else _carica(chiave)
            s = s[s.index <= pd.Timestamp(oggi)].dropna().astype(float).sort_index()
            if s.empty or s.index.has_duplicates or not np.isfinite(s).all():
                raise ValueError("Serie non valida")
        except _ERRORI:
            # Gli errori delle fonti possono contenere dati di contatto.
            meta["errore"] = "Segnale assente o non valido."
            continue
        segnali[chiave] = s
        meta.update(barre=len(s), prima=s.index[0].date().isoformat(), ultima=s.index[-1].date().isoformat())
    esterni = {k: s for k, s in segnali.items() if k in _ESTERNI}
    if esterni and not offline:
        dati.scrivi_csv(file, pd.DataFrame(esterni))
    tabella = pd.DataFrame(segnali) if segnali else pd.DataFrame(index=pd.DatetimeIndex([]))
    dati.scrivi_csv(dest / "segnali.csv", tabella)
    return info
