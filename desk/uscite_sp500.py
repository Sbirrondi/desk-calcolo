"""H2: uscite dall'S&P 500 per dimensione, misurate contro SPY (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-piccoli-lotti-regole.md` (repo privato), ipotesi H2: i fondi indice
vendono per obbligo alla chiusura dell'ultimo giorno nell'indice; si compra lì e si vende dopo 20 sedute (variante 60),
contro SPY, con costi di 2 × (1 $ + 5 punti base) su 1.000 $. Bocciata se, su almeno 50 eventi, l'eccesso medio dopo i
costi non è positivo con t ≥ 3. Il t si calcola raggruppando le uscite dello stesso giorno (spesso sono più di una).

Elenco storico: github.com/fja05680/sp500 (`S&P 500 Ticker Intervals.csv`, `end_date` = primo giorno fuori). Le uscite
per fusione o fallimento si riconoscono perché il titolo non ha prezzo dopo l'uscita; i cambi di simbolo perché la
stessa società riparte con un altro simbolo entro 5 giorni. Yahoo tiene solo i simboli vivi: la copertura è dichiarata
e il campione pende verso chi è sopravvissuto (errore a favore). I test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

URL_INTERVALLI = "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Ticker%20Intervals.csv"
FILE = Path("dati/backtest/uscite_sp500.json")
COSTO = 2 * (1.0 / 1000.0 + 0.0005)
DURATE = (20, 60)
MIN_EVENTI = 50
T_MIN = 3.0


def uscite(df: pd.DataFrame) -> pd.DataFrame:
    """Una riga per uscita: ticker, società, primo giorno fuori. Tolti i simboli riusati e i cambi di simbolo."""
    d = df.copy()
    d["inizio"] = pd.to_datetime(d["start_date"])
    d["fine"] = pd.to_datetime(d["end_date"])
    ultima = d.sort_values("inizio").groupby("ticker").tail(1).set_index("ticker")["company"]
    d["riusato"] = d["company"] != d["ticker"].map(ultima)
    out = []
    for _, r in d[d["fine"].notna() & ~d["riusato"]].iterrows():
        stessa = d[(d["company"] == r["company"]) & (d["ticker"] != r["ticker"])]
        if ((stessa["inizio"] - r["fine"]).abs() <= pd.Timedelta(days=5)).any():
            continue                                    # cambio di simbolo, non un'uscita
        out.append({"ticker": r["ticker"], "societa": r["company"], "fuori_dal": r["fine"]})
    return pd.DataFrame(out, columns=["ticker", "societa", "fuori_dal"])


def esito(prezzi: pd.Series, spy: pd.Series, fuori_dal: pd.Timestamp, durata: int) -> dict | None:
    """Acquisto alla chiusura dell'ultima seduta nell'indice, vendita dopo `durata` sedute; None se manca un prezzo."""
    s = prezzi.dropna()
    prima = s[s.index < fuori_dal]
    if prima.empty or (fuori_dal - prima.index[-1]).days > 5:
        return None
    t0 = prima.index[-1]
    dopo = s[s.index > t0]
    if len(dopo) < durata:
        return None                                     # fusione, fallimento o prezzi finiti
    t1 = dopo.index[durata - 1]
    sp = spy.dropna()
    if t0 not in sp.index or t1 not in sp.index:
        return None
    r = float(s[t1] / s[t0] - 1)
    rs = float(sp[t1] / sp[t0] - 1)
    return {"giorno": str(t0.date()), "rendimento": round(r, 5), "spy": round(rs, 5),
            "eccesso": round(r - rs - COSTO, 5)}


def sintesi(righe: list[dict]) -> dict:
    if not righe:
        return {"eventi": 0, "verdetto": "eventi insufficienti"}
    d = pd.DataFrame(righe)
    per_giorno = d.groupby("giorno")["eccesso"].mean()
    n_g = len(per_giorno)
    media = float(d["eccesso"].mean())
    t = float(per_giorno.mean() / (per_giorno.std(ddof=1) / math.sqrt(n_g))) if n_g > 2 else float("nan")
    if len(d) < MIN_EVENTI:
        verdetto = "eventi insufficienti"
    elif media > 0 and t >= T_MIN:
        verdetto = "passa"
    else:
        verdetto = "bocciata"
    return {"eventi": int(len(d)), "giorni": int(n_g), "eccesso_medio": round(media, 5),
            "eccesso_mediano": round(float(d["eccesso"].median()), 5), "t_per_giorno": round(t, 2),
            "quota_positivi": round(float((d["eccesso"] > 0).mean()), 3), "verdetto": verdetto}


def per_periodo(righe: list[dict]) -> dict:
    d = [r for r in righe]
    return {"fino_2009": sintesi([r for r in d if r["giorno"] < "2010"]),
            "dal_2010": sintesi([r for r in d if r["giorno"] >= "2010"])}


def _prezzi(tickers: list[str]) -> dict[str, pd.Series]:  # pragma: no cover - rete
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), 100):
        blocco = tickers[i:i + 100]
        h = yf.download(blocco, start="1995-06-01", auto_adjust=True, progress=False, threads=True)["Close"]
        if isinstance(h, pd.Series):
            h = h.to_frame(blocco[0])
        for t in blocco:
            if t in h and h[t].notna().sum() > 0:
                s = h[t].dropna()
                s.index = pd.DatetimeIndex(s.index).tz_localize(None)
                out[t] = s
    return out


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    u = uscite(pd.read_csv(URL_INTERVALLI))
    simboli = sorted({t.replace(".", "-") for t in u["ticker"]} | {"SPY"})
    prezzi = _prezzi(simboli)
    spy = prezzi["SPY"]
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "uscite": int(len(u)),
           "con_prezzi": int(sum(t.replace(".", "-") in prezzi for t in u["ticker"])), "risultati": {}}
    for durata in DURATE:
        righe = []
        for _, r in u.iterrows():
            p = prezzi.get(r["ticker"].replace(".", "-"))
            if p is None:
                continue
            e = esito(p, spy, r["fuori_dal"], durata)
            if e:
                righe.append({"ticker": r["ticker"], **e})
        out["risultati"][f"sedute_{durata}"] = {"tutto": sintesi(righe), **per_periodo(righe), "eventi": righe}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out["risultati"].items():
        print(k, v["tutto"], v["dal_2010"])


if __name__ == "__main__":  # pragma: no cover
    main()
