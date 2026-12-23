"""Stop e obiettivi sulle azioni singole: cosa cambiano dopo tasse e costi a 1.000 € (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-stop-obiettivi-regole.md` (repo privato). Ingressi alla chiusura ogni
21 sedute sui membri dell'S&P 500 di quel giorno (elenco fja05680), tenuta fino a 252 sedute; stop e obiettivi
controllati sul minimo e sul massimo del giorno, con il salto all'apertura; se i prezzi finiscono prima (fusione,
uscita dalla borsa) si esce all'ultima chiusura. I prezzi di Yahoo non hanno i titoli usciti
dalla borsa: le conclusioni valgono come confronto tra regole. Gira nelle Actions pubbliche (controllo.yml, modo
`stop_obiettivi`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, membri_al, simbolo_yahoo

FILE = Path("dati/backtest/stop_obiettivi.json")
ORIZZONTE = 252
PASSO = 21
COSTO = 2 * (1.0 / 1000.0 + 0.0005)
ALIQUOTA = 0.26
REGOLE = {
    "nessuno": {},
    "stop_10": {"stop": -0.10}, "stop_15": {"stop": -0.15}, "stop_20": {"stop": -0.20}, "stop_30": {"stop": -0.30},
    "stop_vol": {"stop_vol": 2.0},
    "obiettivo_20": {"obiettivo": 0.20}, "obiettivo_30": {"obiettivo": 0.30},
}
GRUPPI = (("tranquilli", 0.0, 0.25), ("medi", 0.25, 0.50), ("volatili", 0.50, 9.0))


def percorso(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, c0: float,
             stop: float | None = None, obiettivo: float | None = None) -> dict:
    """o, h, l, c: le sedute DOPO l'ingresso (fino all'orizzonte). Rendimento lordo, tipo di uscita, salto."""
    n = len(c)
    i_s = i_o = n
    if stop is not None:
        lv = c0 * (1 + stop)
        tocchi = np.flatnonzero(l <= lv)
        i_s = int(tocchi[0]) if tocchi.size else n
    if obiettivo is not None:
        tv = c0 * (1 + obiettivo)
        tocchi = np.flatnonzero(h >= tv)
        i_o = int(tocchi[0]) if tocchi.size else n
    if i_s < n and i_s <= i_o:                               # stesso giorno: prima lo stop (prudente)
        prezzo = min(o[i_s], lv) if not math.isnan(o[i_s]) else lv
        return {"r": prezzo / c0 - 1, "uscita": "stop", "salto": bool(o[i_s] < lv), "finale": c[-1] / c0 - 1}
    if i_o < n:
        prezzo = max(o[i_o], tv) if not math.isnan(o[i_o]) else tv
        return {"r": prezzo / c0 - 1, "uscita": "obiettivo", "salto": bool(o[i_o] > tv), "finale": c[-1] / c0 - 1}
    return {"r": c[-1] / c0 - 1, "uscita": "fine", "salto": False, "finale": c[-1] / c0 - 1}


def netto(r: float) -> float:
    """Costi e 26% (le perdite valgono un credito del 26%: minusvalenze compensabili sulle azioni singole)."""
    return (r - COSTO) * (1 - ALIQUOTA)


def misure(righe: list[dict], base: list[dict] | None = None, mesi: list[str] | None = None) -> dict:
    if not righe:
        return {"operazioni": 0}
    n = np.array([x["netto"] for x in righe])
    out = {"operazioni": int(n.size), "media": round(float(n.mean()), 4), "mediana": round(float(np.median(n)), 4),
           "p5": round(float(np.percentile(n, 5)), 4), "peggiore": round(float(n.min()), 4)}
    stop = [x for x in righe if x["uscita"] == "stop"]
    if stop:
        out["quota_stop"] = round(len(stop) / n.size, 3)
        out["quota_salti_sullo_stop"] = round(sum(x["salto"] for x in stop) / len(stop), 3)
        out["stop_poi_sopra_ingresso"] = round(sum(x["finale"] > 0 for x in stop) / len(stop), 3)
    ob = [x for x in righe if x["uscita"] == "obiettivo"]
    if ob:
        out["quota_obiettivo"] = round(len(ob) / n.size, 3)
        out["obiettivo_poi_sopra_del_doppio"] = round(sum(x["finale"] > 2 * x["r"] for x in ob) / len(ob), 3)
    if base is not None and mesi is not None:
        d = pd.Series(n - np.array([x["netto"] for x in base])).groupby(pd.Series(mesi)).mean()
        t = float(d.mean() / (d.std(ddof=1) / math.sqrt(len(d)))) if len(d) > 2 and d.std(ddof=1) > 0 else 0.0
        out["differenza_media"] = round(float(d.mean()), 4)
        out["t_differenza"] = round(t, 2)
    return out


def peso_dei_migliori(righe: list[dict], quota: float = 0.05) -> float:
    n = np.sort(np.array([x["netto"] for x in righe]))[::-1]
    k = max(1, int(len(n) * quota))
    tot = n.sum()
    return round(float(n[:k].sum() / tot), 3) if tot > 0 else float("nan")


def giudizio(m: dict, base: dict) -> str:
    if m.get("t_differenza", 0) < -2 and m.get("differenza_media", 0) < 0:
        return "dannosa"
    if m["p5"] - base["p5"] >= 0.05 * (1 - ALIQUOTA):
        return "utile"
    return "indifferente"


def operazioni(O, H, L, C, iv, regole=REGOLE) -> dict[str, list[dict]]:
    """O, H, L, C: DataFrame (date × simboli Yahoo). Ritorna, per regola, l'elenco delle operazioni."""
    rend = np.log(C).diff()
    vol = rend.rolling(252, min_periods=240).std() * math.sqrt(252)
    date = C.index
    out = {k: [] for k in regole}
    for i in range(252, len(date) - ORIZZONTE, PASSO):
        giorno = date[i]
        for t in membri_al(iv, giorno):
            y = simbolo_yahoo(t)
            if y not in C.columns:
                continue
            c0, v = C[y].iat[i], vol[y].iat[i]
            if not (c0 > 0) or not (v > 0):
                continue
            sl = slice(i + 1, i + 1 + ORIZZONTE)
            c = C[y].values[sl]
            buchi = np.flatnonzero(np.isnan(c))
            fine = int(buchi[0]) if buchi.size else len(c)    # prezzi finiti (fusione, uscita): si esce all'ultimo
            if fine < 1:
                continue
            c = c[:fine]
            o, h, l = O[y].values[sl][:fine], H[y].values[sl][:fine], L[y].values[sl][:fine]
            h = np.where(np.isnan(h), c, h)
            l = np.where(np.isnan(l), c, l)
            for k, r in regole.items():
                stop = r.get("stop")
                if "stop_vol" in r:
                    stop = -r["stop_vol"] * v * math.sqrt(PASSO / 252)
                p = percorso(o, h, l, c, c0, stop, r.get("obiettivo"))
                out[k].append({"mese": str(giorno.date())[:7], "vol": float(v), "netto": netto(p["r"]),
                               "r": p["r"], "uscita": p["uscita"], "salto": p["salto"], "finale": p["finale"]})
    return out


def resoconto(ops: dict[str, list[dict]]) -> dict:
    res = {}
    for nome, lo, hi in (("tutti", 0.0, 9.0),) + GRUPPI:
        sel = {k: [x for x in v if lo <= x["vol"] < hi] for k, v in ops.items()}
        base = sel["nessuno"]
        mesi = [x["mese"] for x in base]
        g = {"nessuno": {**misure(base), "peso_del_5pct_migliore": peso_dei_migliori(base) if base else None}}
        for k, v in sel.items():
            if k == "nessuno" or not v:
                continue
            m = misure(v, base, mesi)
            m["giudizio"] = giudizio(m, g["nessuno"])
            g[k] = m
        res[nome] = g
    return res


def _ohlc(tickers: list[str], dal: str):  # pragma: no cover - rete
    import yfinance as yf
    parti = {k: [] for k in ("Open", "High", "Low", "Close")}
    for k in range(0, len(tickers), 150):
        d = yf.download(tickers[k:k + 150], start=dal, auto_adjust=True, progress=False, threads=True)
        for c in parti:
            parti[c].append(d[c])
    out = []
    for c in ("Open", "High", "Low", "Close"):
        P = pd.concat(parti[c], axis=1)
        P = P.loc[:, ~P.columns.duplicated()]
        P.index = pd.DatetimeIndex(P.index).tz_localize(None)
        out.append(P)
    return out


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    testo = urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8")
    iv = intervalli(pd.read_csv(io.StringIO(testo)))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    simboli = sorted({simbolo_yahoo(t) for t in iv["ticker"]} | {"SPY"})
    O, H, L, C = _ohlc(simboli, "1999-06-01")
    spy = C["SPY"].dropna()
    O, H, L, C = (x.reindex(spy.index) for x in (O, H, L, C))
    ops = operazioni(O, H, L, C, iv)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"),
           "titoli_con_prezzo": int(C.notna().any().sum()), "titoli_nell_elenco": int(iv["ticker"].nunique()),
           "periodi": {"dal_2001": resoconto(ops),
                       "dal_2010": resoconto({k: [x for x in v if x["mese"] >= "2010"] for k, v in ops.items()})}}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for g, v in out["periodi"]["dal_2001"].items():
        print(g, {k: (m.get("media"), m.get("p5"), m.get("giudizio")) for k, m in v.items()})


if __name__ == "__main__":  # pragma: no cover
    main()
