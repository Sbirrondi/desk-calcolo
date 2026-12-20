"""Un solo caricamento per tutti i lotti del banco di prova.

Il catalogo finanziario di market-data-archive è la base della matrice.
Yahoo, tramite lo stesso lettore del backtest, copre l'intraday e sostituisce
eventuali serie mancanti per intero. Mai cucire l'ETF al suo indice.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest, banco_archivio


# F01–F32 del catalogo MDA. Le approssimazioni restano visibili nel manifest
# anche se la release non è accessibile (es. token di sola lettura assente).
_YAHOO = {
    "UST_BILL_0_12M": "BIL", "UST_1_3Y": "SHY", "UST_3_5Y": "IEI", "UST_7_10Y": "IEF",
    "TIPS_1_5Y": "STIP", "US_IG_CORP": "LQD", "MSCI_USA_QUALITY": "SPHQ",
    "MSCI_USA_CYCLICAL": "IYC", "MSCI_USA_SMALL_CAP": "IWM", "MSCI_USA_ENERGY": "XLE",
    "MSCI_USA_MATERIALS": "XLB", "GOLD_SPOT": "GLD", "BCOM_TR": "DJP", "SG_TREND": "DBMF",
    "SP500_LOWVOL_TR": "SPLV", "US_HY_ETF": "HYG", "UST_20Y_ETF": "TLT", "DJ_REIT_CAPPED_TR": "RWR",
    "MSCI_USA_VALUE": "IWD", "TIPS_7_10Y": "TIP", "MSCI_USA_MOMENTUM": "MTUM",
    "NASDAQ_US_SCV_TR": "IWN", "SP500_TR": "SPY", "MSCI_WORLD_EX_USA": "VEA", "MSCI_EM": "EEM",
    "MSCI_USA_SN_QUALITY": "QUAL", "MSCI_USA_IT": "XLK", "MSCI_USA_FINANCIALS": "XLF",
    "MSCI_USA_INDUSTRIALS": "XLI", "MSCI_USA_CONS_DISCR": "XLY", "MSCI_USA_COMM_SERV": "XLC",
    "MSCI_USA_REAL_ESTATE": "XLRE",
}
# Le regole sugli utili, sugli acquisti degli insider e sul carry richiedono
# rispettivamente azioni e cambi. Gli indici ausiliari restano solo segnali.
AZIONI = ("AAPL", "MSFT", "KEY", "FITB")
CAMBI = ("EURUSD=X", "GBPUSD=X")
_EXTRA = AZIONI + CAMBI
_SEGNALI = ("^VIX", "^VIX3M", "^GSPC")
_FREQUENZE = ("giorno", "settimana", "ora")


def scrivi_csv(file: Path, tabella: pd.DataFrame) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    # L'impronta del lotto non deve cambiare con l'orario di compressione.
    compressione = {"method": "gzip", "mtime": 0, "compresslevel": 1} if file.suffix == ".gz" else None
    tabella.to_csv(file, index_label="data", compression=compressione)


def leggi_csv(file: Path) -> pd.DataFrame:
    # Conversione identica dei prezzi anche sulle versioni meno recenti di pandas.
    tabella = pd.read_csv(file, index_col=0, dtype=str).astype(float)
    tabella.index = pd.DatetimeIndex(tabella.index)
    return tabella


def _yahoo(ticker: str, barre: str, oggi: date, cache: Path) -> pd.DataFrame:
    """Cache per data e frequenza. Scarta la seduta odierna potenzialmente aperta."""
    file = cache / oggi.isoformat() / f"yahoo-{ticker}-{barre}.csv.gz"
    if file.exists():
        try:
            tabella = leggi_csv(file)
            if ("Close" in tabella and not tabella.empty and tabella.index.is_unique
                    and tabella.index.is_monotonic_increasing and tabella.index[-1].date() < oggi
                    and np.isfinite(tabella).all().all() and (tabella > 0).all().all()):
                return tabella
        except (OSError, EOFError, ValueError, TypeError):
            pass

    def colonna(nome: str) -> pd.Series:
        try:
            s = backtest.storico_yahoo(ticker, nome, barre)
        except Exception:
            # Gli errori della libreria possono contenere URL firmati.
            raise ValueError("Storico Yahoo assente") from None
        s = s.astype(float).sort_index()
        s = s[s.index < pd.Timestamp(oggi)]
        if s.empty or not s.index.is_unique or not np.isfinite(s).all() or (s <= 0).any():
            raise ValueError("Serie Yahoo incompleta o non valida")
        return s

    prezzi = colonna("Close").to_frame("Close")
    # Solo overnight richiede un secondo scaricamento sullo stesso ticker.
    if barre == "ora" and ticker not in _SEGNALI + CAMBI:
        try:
            aperture = colonna("Open").reindex(prezzi.index)
            if aperture.notna().all():
                prezzi["Open"] = aperture
        except ValueError:  # anche senza aperture restano possibili le prove sulla chiusura
            pass
    scrivi_csv(file, prezzi)
    return prezzi


def _settimane(giorni: pd.DataFrame, oggi: date) -> pd.DataFrame:
    # Etichetta di venerdì anche quando è festivo. Nessuna settimana in corso.
    settimane = giorni.resample("W-FRI").last().dropna()
    return settimane[settimane.index < pd.Timestamp(oggi)]


def prepara(dest: Path, cache: Path, oggi: date, *, archivio: Path | None = None,
            offline: bool = False) -> dict:
    """Crea un manifest pubblico e tre tabelle private per i processi senza rete."""
    if offline and archivio is None:
        raise ValueError("Per lavorare senza rete indica un archivio locale.")
    try:
        chiusure, info = banco_archivio.carica(cache, oggi, locale=archivio)
    except ValueError:
        if archivio is not None:
            raise
        chiusure, info = {}, {"origine": "Yahoo Finance", "mercati": {},
                              "avviso": "Release MDA non disponibile o non verificabile."}

    catalogo = info.pop("mercati")
    manifest = {**info, "data": oggi.isoformat(), "mercati": {}, "segnali": {}}
    tabelle = {b: {} for b in _FREQUENZE}
    for mercato in sorted(set(_YAHOO).union(catalogo, _EXTRA, _SEGNALI)):
        gruppo = "segnali" if mercato in _SEGNALI else "mercati"
        scheda = manifest[gruppo][mercato] = {}
        ticker = _YAHOO.get(mercato, mercato if mercato in _EXTRA + _SEGNALI else None)
        for barre in ("giorno", "ora"):
            if barre == "giorno" and mercato in chiusure:
                prezzi = chiusure[mercato].to_frame("Close")
                meta = {**catalogo[mercato], "origine": "market-data-archive"}
            elif offline or ticker is None:
                motivo = "Yahoo disattivato offline." if offline else "Nessun simbolo Yahoo per questa serie."
                scheda[barre] = {"errore": catalogo.get(mercato, {}).get("errore", motivo)
                                 if barre == "giorno" else motivo}
                continue
            else:
                meta = {"fonte": "Yahoo Finance", "codice": ticker,
                        "proxy": mercato in _YAHOO and ticker not in {"HYG", "TLT"}}
                if barre == "giorno" and mercato in catalogo:
                    meta["motivo_sostituzione"] = catalogo[mercato]["errore"]
                try:
                    prezzi = _yahoo(ticker, barre, oggi, cache)
                except ValueError:
                    scheda[barre] = {**meta, "errore": "Storico Yahoo assente o non valido."}
                    continue

            frequenze = {barre: prezzi}
            if barre == "giorno":
                frequenze["settimana"] = _settimane(prezzi, oggi)
            for frequenza, valori in frequenze.items():
                if valori.empty:
                    scheda[frequenza] = {"errore": "Nessuna settimana conclusa."}
                    continue
                tabelle[frequenza][mercato] = valori["Close"]
                if "Open" in valori:
                    tabelle[frequenza]["Open:" + mercato] = valori["Open"]
                scheda[frequenza] = {
                    **meta, "barre": len(valori), "aperture": "Open" in valori,
                    "prima": valori.index[0].date().isoformat(), "ultima": valori.index[-1].date().isoformat(),
                }
        scheda.setdefault("settimana", scheda["giorno"])

    for barre, serie in tabelle.items():
        scrivi_csv(dest / f"{barre}.csv.gz", pd.DataFrame(serie).sort_index())
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, allow_nan=False, indent=2),
                                        encoding="utf-8")
    return manifest


def leggi(dest: Path, barre: str) -> tuple[dict[str, pd.Series], dict[str, pd.Series], dict]:
    """Legge solo il lotto richiesto, conservando il calendario di ogni serie."""
    if barre not in _FREQUENZE:
        raise ValueError("Frequenza sconosciuta")
    tabella = leggi_csv(dest / f"{barre}.csv.gz")
    chiusure, aperture = {}, {}
    for nome, valori in tabella.items():
        if nome.startswith("Open:"):
            aperture[nome[5:]] = valori.dropna().rename(nome[5:])
        else:
            chiusure[nome] = valori.dropna()
    return chiusure, aperture, json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
