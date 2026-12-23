"""B-176 · Controllo indipendente della regola FINRA su SPY (23/12/2026).

Ricalcola da zero, senza usare `backtest`, `portafogli` né `volume_short`, la strategia
`idee/strategie/2026-12-21-spy-volume-short-finra.md`: quota short = short / totale FINRA del giorno D, usabile dalla
prima seduta di SPY dopo D; media a 5 valori, z sugli ultimi 252 (almeno 126); isteresi; la decisione presa alla
seduta t si esegue alla chiusura di t e guadagna il rendimento da t a t+1; 5 punti base per unità scambiata.
`confronta` mette accanto il motore e segnala gli scarti oltre 0,05.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

SOGLIA_SCARTO = 0.05


def quota_short(righe: pd.DataFrame, simbolo: str = "SPY") -> pd.Series:
    """Quota short per giorno FINRA (data del file). Una riga per giorno; righe con totale nullo scartate."""
    r = righe[(righe["simbolo"] == simbolo) & (righe["totale"] > 0)]
    if r["data"].duplicated().any():
        raise ValueError("più righe per lo stesso giorno: l'archivio deve averne una")
    return pd.Series((r["short"] / r["totale"]).to_numpy(float), index=pd.to_datetime(r["data"])).sort_index()


def disponibile(q: pd.Series, sedute: pd.DatetimeIndex) -> pd.Series:
    """Ogni valore passa alla prima seduta di borsa *dopo* la sua data (il file esce la sera)."""
    pos = np.searchsorted(sedute.to_numpy(), q.index.to_numpy(), side="right")
    ok = pos < len(sedute)
    s = pd.Series(q.to_numpy()[ok], index=sedute[pos[ok]])
    return s[~s.index.duplicated(keep="last")]


def zeta(x: np.ndarray, media: int = 5, finestra: int = 252) -> np.ndarray:
    """Media mobile di `media` valori, poi z rispetto agli ultimi `finestra` valori della media (inclusa l'ultima)."""
    n = len(x)
    m = np.full(n, np.nan)
    for i in range(media - 1, n):
        m[i] = x[i - media + 1:i + 1].mean()
    z = np.full(n, np.nan)
    minimo = finestra // 2
    for i in range(n):
        w = m[max(0, i - finestra + 1):i + 1]
        w = w[~np.isnan(w)]
        if len(w) >= minimo and not math.isnan(m[i]):
            sd = w.std(ddof=1)
            if sd > 0:
                z[i] = (m[i] - w.mean()) / sd
    return z


def stati(z: np.ndarray, entrata: float, uscita: float, verso: int = 1) -> np.ndarray:
    """1 = investiti. Con verso −1 si guarda −z. Si entra sopra `entrata`, si esce sotto `uscita`."""
    out, dentro = np.full(len(z), np.nan), False
    for i, v in enumerate(z):
        if math.isnan(v):
            continue
        v = v if verso >= 0 else -v
        if not dentro and v > entrata:
            dentro = True
        elif dentro and v < uscita:
            dentro = False
        out[i] = 1.0 if dentro else 0.0
    return out


def simula(prezzi: pd.Series, stato: pd.Series, costi_bps: float = 5.0) -> pd.DataFrame:
    """Rendimento netto per seduta: posizione decisa a t (chiusura) applicata al rendimento da t a t+1."""
    p = prezzi.astype(float)
    st = stato.reindex(p.index).ffill().fillna(0.0)
    r = p.pct_change()
    pos = st.shift(1).fillna(0.0)
    costo = st.diff().abs().fillna(st.iloc[0] if len(st) else 0.0) * costi_bps / 1e4
    netto = pos * r.fillna(0.0) - costo.shift(1).fillna(0.0)
    return pd.DataFrame({"r": netto, "pos": pos})


def metriche(sim: pd.DataFrame, dal=None, al=None) -> dict:
    s = sim.loc[pd.Timestamp(dal) if dal else None:pd.Timestamp(al) if al else None]
    r = s["r"]
    sd = r.std(ddof=1)
    curva = (1 + r).cumprod()
    uscite = s.index[(s["pos"].diff() < 0).to_numpy()]
    return {"sharpe": round(float(r.mean() / sd * math.sqrt(252)), 4) if sd > 0 else None,
            "esposizione": round(float(s["pos"].mean()), 4),
            "max_drawdown": round(float((curva / curva.cummax() - 1).min()), 4),
            "uscite": [d.date().isoformat() for d in uscite]}


def strategia(righe: pd.DataFrame, prezzi: pd.Series, entrata: float, uscita: float, verso: int = -1,
              media: int = 5, finestra: int = 252, costi_bps: float = 5.0, dal=None) -> pd.DataFrame:
    p = prezzi.dropna().sort_index()
    if dal:
        p = p[p.index >= pd.Timestamp(dal)]
    q = disponibile(quota_short(righe), p.index)
    q = q[q.index >= p.index[0]]
    st = pd.Series(stati(zeta(q.to_numpy(), media, finestra), entrata, uscita, verso), index=q.index).dropna()
    return simula(p, st, costi_bps)


def confronta(mio: dict, motore: dict) -> dict:
    """Scarti fra il ricalcolo e il motore; `allarme` se Sharpe o esposizione differiscono di più di 0,05."""
    ds = abs((mio["sharpe"] or 0) - (motore["sharpe"] or 0))
    de = abs(mio["esposizione"] - motore["esposizione"])
    a, b = set(mio.get("uscite", [])), set(motore.get("uscite", []))
    return {"scarto_sharpe": round(ds, 4), "scarto_esposizione": round(de, 4),
            "uscite_solo_mie": sorted(a - b), "uscite_solo_motore": sorted(b - a),
            "allarme": bool(ds > SOGLIA_SCARTO or de > SOGLIA_SCARTO)}
