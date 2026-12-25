"""Azioni di società già quotate consegnate ai soci di un'altra società: pressione e rimbalzo (25/12/2026).

Regole scritte prima in `analisi/claude/2026-12-25-distribuzioni-quotate-regole.md` (repo privato). Due prove:
A, da 10 sedute prima a 10 dopo la consegna (chi non voleva le azioni vende: il titolo dovrebbe fare peggio);
B, dalla 20ª alla 120ª seduta dopo la consegna (rimbalzo). Rendimento meno quello della borsa del paese, costo 0,30%.
Elenco in `config/distribuzioni_quotate.yaml`; mancano le società senza prezzi gratuiti. I test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import yaml

CONFIG = Path("config/distribuzioni_quotate.yaml")
FILE = Path("dati/backtest/distribuzioni_quotate.json")
COSTO = 0.003
# nome: (seduta di inizio, seduta di fine, segno: -1 al ribasso, +1 al rialzo); 0 = giorno della consegna
PROVE = {"A_pressione": (-10, 10, -1), "B_rimbalzo": (20, 120, 1)}
MIN_EVENTI = 30


def eccesso(prezzi: pd.Series, indice: pd.Series, consegna: pd.Timestamp, da: int, a: int) -> float | str:
    """Rendimento del titolo meno quello dell'indice tra due sedute contate dalla consegna; il motivo se non si misura."""
    s = prezzi.dropna()
    zero = int(s.index.searchsorted(consegna))
    if zero >= len(s) or (s.index[zero] - consegna).days > 7 or zero + da < 0:
        return "titolo senza prezzi alla consegna"
    if zero + a >= len(s):
        return "finestra non ancora chiusa"
    t0, t1 = s.index[zero + da], s.index[zero + a]
    b0, b1 = (indice.dropna().loc[:t].tail(1) for t in (t0, t1))
    if b0.empty or (t0 - b0.index[0]).days > 7 or (t1 - b1.index[0]).days > 7:
        return "indice senza prezzi in quei giorni"
    return float(s[t1] / s[t0] - b1.iloc[0] / b0.iloc[0])


def sintesi(righe: list[dict], prova: str) -> dict:
    segno = PROVE[prova][2]
    d = pd.DataFrame([{"mese": r["consegna"][:7], "x": segno * r[prova] - COSTO} for r in righe
                      if r.get(prova) is not None and not r.get("esclusa")])
    if d.empty:
        return {"eventi": 0, "verdetto": "nessun dato"}
    m = d.groupby("mese")["x"].mean()
    t = float(m.mean() / (m.std(ddof=1) / math.sqrt(len(m)))) if len(m) > 2 else float("nan")
    media, mediana = float(d["x"].mean()), float(d["x"].median())
    if len(d) >= MIN_EVENTI and media > 0 and t >= 3:
        v = "passa"
    elif media > 0 and mediana > 0 and t >= 2:
        v = "da simulare"
    else:
        v = "no"
    return {"eventi": int(len(d)), "mesi": int(len(m)), "media_netta": round(media, 5), "mediana_netta": round(mediana, 5),
            "t_per_mese": round(t, 2), "quota_a_favore": round(float((d["x"] > 0).mean()), 3),
            "senza_3_migliori": round(float(d["x"].sort_values().iloc[:-3].mean()), 5) if len(d) > 3 else None, "verdetto": v}


def calcola(prezzi: pd.DataFrame, conf: dict) -> dict:
    righe = []
    for e in conf["eventi"]:
        r = {"simbolo": e["simbolo"], "da": e["da"], "consegna": str(e["consegna"]), "quota": e["quota"],
             "verificata": bool(e.get("verificata")), "esclusa": e.get("esclusa")}
        ind = conf["indici"][e["indice"]]
        for nome, (da, a, _) in PROVE.items():
            x = "simbolo senza prezzi"
            if e["simbolo"] in prezzi and ind in prezzi:
                x = eccesso(prezzi[e["simbolo"]], prezzi[ind], pd.Timestamp(e["consegna"]), da, a)
            r[nome] = None if isinstance(x, str) else round(x, 5)
            if isinstance(x, str):
                r["motivo"] = x
        righe.append(r)
    return {"sintesi": {p: sintesi(righe, p) for p in PROVE},
            "sintesi_date_verificate": {p: sintesi([r for r in righe if r["verificata"]], p) for p in PROVE}, "eventi": righe}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import yfinance as yf
    conf = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    simboli = sorted({e["simbolo"] for e in conf["eventi"]} | set(conf["indici"].values()))
    h = yf.download(simboli, start="1995-01-01", auto_adjust=True, progress=False, threads=True)["Close"]
    h.index = pd.DatetimeIndex(h.index).tz_localize(None)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), **calcola(h, conf)}
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
