"""Quanto è gonfiato lo Sharpe di un portafoglio di strategie scelte col senno di poi.

Le strategie promosse sono state scelte guardando tutto il loro fuori campione (2001-2026). Qui la scelta si rifà
anno per anno con le sole informazioni del tempo: a ogni 1° gennaio si tengono le strategie che con il fuori campione
fino a quel giorno avrebbero passato le soglie del desk (Sharpe ≥ 0,5, Sharpe ≥ confronto − 0,1, drawdown migliore),
si pesano a rischio pari e si tengono per l'anno. Il confronto con lo stesso portafoglio scelto oggi misura il bias di
selezione. Resta un bias che qui non si toglie: le idee stesse sono state pensate nel 2026.

Dati: le curve settimanali fuori campione in `dati/backtest/*.json` (strategie singole, non le combinate).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SETTIMANE = 52


def carica_curve(cartella: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(rendimenti settimanali delle strategie, rendimenti dei loro confronti), colonne = nome del file."""
    strat, conf = {}, {}
    for f in sorted(Path(cartella).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        c = d.get("curva_fuori_campione") or {}
        if "componenti" in d or not c.get("date"):
            continue
        idx = pd.to_datetime(c["date"])
        nome = f.stem
        strat[nome] = pd.Series(c["strategia"], index=idx, dtype=float).pct_change()
        conf[nome] = pd.Series(c["confronto"], index=idx, dtype=float).pct_change()
    return pd.DataFrame(strat).sort_index(), pd.DataFrame(conf).sort_index()


def _sharpe(r: pd.Series) -> float:
    r = r.dropna()
    return float(r.mean() / r.std() * np.sqrt(SETTIMANE)) if len(r) > 2 and r.std() > 0 else float("nan")


def _drawdown(r: pd.Series) -> float:
    v = (1 + r.dropna()).cumprod()
    return float((v / v.cummax() - 1).min()) if len(v) else 0.0


def passa(r: pd.Series, b: pd.Series, anni_minimi: float = 3.0) -> bool:
    r, b = r.dropna(), b.reindex(r.dropna().index).fillna(0.0)
    if len(r) < anni_minimi * SETTIMANE:
        return False
    s, sb = _sharpe(r), _sharpe(b)
    return bool(s >= 0.5 and s >= sb - 0.1 and _drawdown(r) > _drawdown(b))


def pesi_rischio_pari(storia: pd.DataFrame, finestra: int = SETTIMANE) -> pd.Series:
    vol = storia.tail(finestra).std()
    pavimento = storia.std() * 0.5  # come in desk/combinata.py: le strategie a lungo ferme non prendono tutto
    inv = 1 / np.maximum(vol, pavimento).replace(0, np.nan)
    return (inv / inv.sum()).fillna(0.0)


def selezione_walk_forward(ret: pd.DataFrame, conf: pd.DataFrame, dal: int = 2008, anni_minimi: float = 3.0
                           ) -> tuple[pd.Series, dict[int, list[str]]]:
    """Rendimenti settimanali del portafoglio scelto ogni 1° gennaio con le sole informazioni del tempo."""
    parti, scelte = [], {}
    for anno in range(dal, int(ret.index.max().year) + 1):
        inizio = pd.Timestamp(anno, 1, 1)
        prima, dopo = ret[ret.index < inizio], ret[(ret.index >= inizio) & (ret.index < pd.Timestamp(anno + 1, 1, 1))]
        ok = [x for x in ret.columns if passa(prima[x], conf[x][conf.index < inizio], anni_minimi)
              and dopo[x].notna().any()]
        scelte[anno] = ok
        if not ok or dopo.empty:
            parti.append(pd.Series(0.0, index=dopo.index))
            continue
        w = pesi_rischio_pari(prima[ok].dropna(how="all"))
        parti.append((dopo[ok].fillna(0.0) * w).sum(axis=1))
    return pd.concat(parti), scelte


def col_senno_di_poi(ret: pd.DataFrame, nomi: list[str]) -> pd.Series:
    """Le strategie scelte oggi, a rischio pari ricalcolato ogni anno con la storia fino a quel giorno."""
    parti = []
    for anno in sorted(set(ret.index.year)):
        inizio = pd.Timestamp(anno, 1, 1)
        prima, dopo = ret.loc[ret.index < inizio, nomi], ret.loc[(ret.index >= inizio) & (ret.index.year == anno), nomi]
        disponibili = [x for x in nomi if prima[x].notna().sum() >= SETTIMANE // 2]
        if not disponibili:
            continue
        w = pesi_rischio_pari(prima[disponibili].dropna(how="all"))
        parti.append((dopo[disponibili].fillna(0.0) * w).sum(axis=1))
    return pd.concat(parti)


def riassunto(r: pd.Series) -> dict:
    r = r.dropna()
    return {"sharpe": round(_sharpe(r), 2), "rendimento_annuo": round(float((1 + r).prod() ** (SETTIMANE / len(r)) - 1), 4),
            "max_drawdown": round(_drawdown(r), 4), "dal": str(r.index.min().date()), "settimane": len(r)}
