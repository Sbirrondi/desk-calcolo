"""B-035. Remunerazione facoltativa della liquidità in USD e tasso per lo Sharpe.

DTB3 è quotato a sconto. Come approssimazione lo trattiamo da tasso annuo
effettivo e lo ripartiamo sulle 252 sedute del motore. Le date della serie
in memoria sono quelle di disponibilità, già ritardate dalla fonte.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from . import fonti_quant

FONTE = "fred:DTB3"
RITARDO = 2  # giorni di calendario, convenzione FRED giornaliera di fonti_quant
GIORNI_ANNO = 252


def valida(fonte: str | None) -> None:
    if fonte is not None and fonte != FONTE:
        raise ValueError(f"liquidita ammette solo {FONTE}")


def carica(s, cartella_csv: Path | None) -> None:
    """Usa lo stesso ritardo per il CSV grezzo locale a due colonne e per FRED."""
    if not s.liquidita or s.serie_liquidita is not None:
        return
    if cartella_csv is not None:
        file = Path(cartella_csv) / "fred_DTB3.csv"
        s.serie_liquidita = fonti_quant.serie_fred_da_csv(file.read_text(encoding="utf-8"), RITARDO)
    else:  # pragma: no cover - rete
        s.serie_liquidita = fonti_quant.storico_fred("DTB3", RITARDO)


def tassi(s, indice: pd.DatetimeIndex) -> pd.Series | None:
    """Interesse per barra sull'intero capitale. Una volta per notte, mai su una barra intraday successiva."""
    if not s.liquidita:
        return None
    serie = s.serie_liquidita
    if serie is None or serie.dropna().empty:
        raise ValueError("Manca la serie DTB3 per remunerare la liquidità")
    if not serie.index.is_monotonic_increasing or serie.index.has_duplicates:
        raise ValueError("Le date di DTB3 devono essere crescenti e senza duplicati")
    giorni = indice.normalize()
    # La notte di t usa solo dati disponibili entro ieri. Prima della prima pubblicazione la cassa rende zero.
    annuo = serie.dropna().reindex(giorni - pd.Timedelta(days=1), method="ffill").fillna(0).to_numpy(dtype=float)
    if not np.isfinite(annuo).all() or (annuo <= -100).any():
        raise ValueError("Tasso DTB3 non valido")
    annuo = np.where(giorni.duplicated(), 0, annuo)
    return pd.Series((1 + annuo / 100) ** (1 / GIORNI_ANNO) - 1, index=indice)


def giornalieri(tassi_barra: pd.Series | None, indice: pd.DatetimeIndex) -> pd.Series | None:
    """Solo gli interessi maturati sulle barre scelte, anche se il primo giorno è parziale."""
    if tassi_barra is None:
        return None
    return tassi_barra.reindex(indice).groupby(indice.normalize()).sum()


def eccesso(r: pd.Series, tasso: pd.Series | None) -> pd.Series:
    return r if tasso is None else r - tasso.reindex(r.index)
