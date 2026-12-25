"""Cripto, vendite forzate: la regola senza dati (acquisti a limite già pronti sotto l'apertura del giorno).

Regola e soglie in `analisi/claude/2026-12-25-cripto-crolli-regola.md`. La usano `cripto_crolli` (Binance, solo nel privato) e
`cripto_sede` (Kraken, anche nel repo pubblico). Una candela ha open, low, close e `valore` (volume in dollari) per giorno UTC.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

QUANTI, FINESTRA, ETA = 30, 30, 60                   # contratti al giorno, giorni di volume e volatilità, giorni di vita
DISTANZA, VOLTE, OLTRE = 0.10, 3.0, 0.995            # limite: il più lontano fra 10% e 3 volte la volatilità; va superato dello 0,5%
COSTO = 0.0030
GIORNO = pd.Timedelta(days=1)
SENZA_FUNDING = pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def t_prudente(x: pd.Series) -> float:
    """Il più basso tra il t semplice e quello corretto per il legame tra un periodo e il successivo (Newey-West, un ritardo)."""
    n = len(x)
    if n < 3 or not x.std(ddof=1):
        return 0.0
    s = x - x.mean()
    semplice = x.mean() / (x.std(ddof=1) / math.sqrt(n))
    v = float((s**2).sum() + 2 * 0.5 * (s.iloc[1:].values * s.iloc[:-1].values).sum()) / n
    nw = x.mean() / math.sqrt(v / n) if v > 0 else semplice
    return float(min(semplice, nw))


def scelti(serie: dict[str, pd.DataFrame]) -> dict[str, dict[pd.Timestamp, int]]:
    """Per ogni simbolo i giorni in cui è fra i primi 30 per volume mediano dei 30 giorni prima, con il suo posto in classifica."""
    mediane = {}
    for s, k in serie.items():
        v = k["valore"][k["valore"] > 0]
        if len(v) > ETA:
            m = v.rolling(FINESTRA).median().shift(1)
            mediane[s] = m[m.index >= v.index[0] + ETA * GIORNO]
    if not mediane:
        return {}
    posto = pd.DataFrame(mediane).rank(axis=1, ascending=False, method="first")
    return {s: {g: int(p) for g, p in posto[s].items() if p <= QUANTI} for s in posto}


def ordini(k: pd.DataFrame, funding: pd.Series, posti: dict[pd.Timestamp, int], fine: pd.Timestamp) -> list[dict]:
    """Gli ordini eseguiti su un contratto nei giorni di `posti`, come se ci fosse sempre capitale: vedi `senza_leva`."""
    k = k[k["valore"] > 0]
    vol = np.log(k["close"]).diff().rolling(FINESTRA).std().shift(1)
    limite = k["open"] * (1 - (VOLTE * vol).clip(lower=DISTANZA, upper=0.95))
    fatti = []
    for g in k.index[k["low"] <= limite * OLTRE]:
        if g not in posti or g + 2 * GIORNO > fine:
            continue
        p, dopo = float(limite[g]), k.index[k.index >= g + 2 * GIORNO]
        if len(dopo):
            uscita, prezzo, causa = dopo[0], float(k["open"][dopo[0]]), "tempo"
        else:
            uscita, causa = k.index[-1], "contratto chiuso"
            prezzo = float(k["close"][uscita])
        f = funding[(funding.index > g + GIORNO) & (funding.index <= uscita + (0 * GIORNO if causa == "tempo" else GIORNO))]
        pagato = -float(sum(t * float(k["open"].get(d, p)) / p for t, d in zip(f, f.index.normalize())))
        lordo = prezzo / p - 1 + pagato
        fatti.append({"giorno": str(g.date()), "uscita": str(uscita.date()), "posto": posti[g], "chiusa_per": causa, "limite": p,
                      "funding": pagato, "distanza": 1 - p / float(k["open"][g]), "netto": lordo - COSTO, "netto_costi_doppi": lordo - 2 * COSTO})
    return fatti


def senza_leva(righe: list[dict]) -> list[dict]:
    """Ogni ordine vale 1/30 del capitale: ogni notte si mettono ordini solo nei posti liberi, dal gettone più scambiato in giù."""
    tenuti, aperti = [], []
    for g in sorted({r["giorno"] for r in righe}):
        aperti = [r for r in aperti if r["uscita"] > g or (r["uscita"] == g and r["chiusa_per"] != "tempo")]
        liberi = QUANTI - len(aperti)
        nuovi = [r for r in righe if r["giorno"] == g and r["posto"] <= liberi]
        tenuti += nuovi
        aperti += nuovi
    return tenuti


def periodo(righe: list[dict], dal: str, al: str, col: str = "netto") -> dict:
    """Guadagni in quota del capitale, sommati per giorno d'ingresso; il t è sulle settimane, contando a zero quelle vuote."""
    d = pd.DataFrame([r for r in righe if dal <= r["giorno"] <= al], columns=["giorno", col])
    per_giorno = d.groupby("giorno")[col].sum() / QUANTI
    per_giorno.index = pd.to_datetime(per_giorno.index)
    settimane = per_giorno.reindex(pd.date_range(dal, al, freq="D"), fill_value=0.0).resample("W").sum()
    anni = ((pd.Timestamp(al) - pd.Timestamp(dal)).days + 1) / 365.25
    pieno = len(d) > 0
    return {"ordini": len(d), "giorni": len(per_giorno), "settimane": len(settimane), "totale": round(float(per_giorno.sum()), 4),
            "annuo": round(float(per_giorno.sum()) / anni, 4), "t": round(t_prudente(settimane), 2),
            "medio": round(float(d[col].mean()), 4) if pieno else None, "mediano": round(float(d[col].median()), 4) if pieno else None,
            "in_guadagno": round(float((d[col] > 0).mean()), 3) if pieno else None,
            "senza_i_5_giorni_migliori": round(float(per_giorno.sort_values()[:-5].sum()), 4),
            "giorno_peggiore": round(float(per_giorno.min()), 4) if pieno else None,
            "giorno_migliore": round(float(per_giorno.max()), 4) if pieno else None}


def per_anno(righe: list[dict], dal: str, al: str) -> dict:
    return {a: periodo(righe, max(f"{a}-01-01", dal), min(f"{a}-12-31", al)) for a in sorted({r["giorno"][:4] for r in righe})}
