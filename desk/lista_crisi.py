"""Lista da comprare nelle crisi di mercato: titoli dell'S&P 500 scesi del 50% contro SPY (23/12/2026).

Regola scritta prima in `analisi/claude/2026-12-23-lista-crisi-regole.md` (repo privato). Crisi = SPY almeno 20% sotto
il massimo a 252 sedute (nuovo episodio solo dopo un nuovo massimo); titoli = membri di quel giorno almeno 50% sotto il
proprio massimo a 252 sedute, pesi uguali; ingresso alla chiusura seguente, uscita dopo 252 sedute; confronto con SPY
negli stessi giorni dopo tasse e costi, a pari rischio (σ delle 63 sedute prima). Gira nelle Actions pubbliche
(controllo.yml, modo `lista_crisi`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, membri_al, simbolo_yahoo

FILE = Path("dati/backtest/lista_crisi.json")
FINESTRA = 252
CALO_MERCATO = 0.20
CALO_TITOLO = 0.50
TENUTA = 252
VOL = 63
ORDINE_TITOLO = 1.0 / 1000.0 + 0.0005
ORDINE_SPY = 3.0 / 5000.0
ALIQUOTA = 0.26
ESTRAZIONI = 2000
MIN_EPISODI = 8


def segnali(spy: pd.Series) -> list[int]:
    """Indici dei giorni di segnale: primo giorno 20% sotto il massimo a 252 sedute, poi riarmo al nuovo massimo."""
    c = spy.values
    mx = spy.rolling(FINESTRA, min_periods=FINESTRA).max().values
    out, armato = [], True
    for i in range(len(c)):
        if np.isnan(mx[i]):
            continue
        if not armato and c[i] >= mx[i]:
            armato = True
        if armato and c[i] <= mx[i] * (1 - CALO_MERCATO):
            out.append(i)
            armato = False
    return out


def netto(r: float, credito: bool, ordine: float) -> float:
    """Rendimento dopo costi (due ordini) e 26%: credito sulla perdita solo nel caso A."""
    g = r - 2 * ordine
    if g >= 0:
        return g * (1 - ALIQUOTA)
    return g * (1 - ALIQUOTA) if credito else g


def episodio(C: pd.DataFrame, iv, i: int, rng: np.random.Generator) -> dict | None:
    date = C.index
    e, u = i + 1, i + 1 + TENUTA
    if u >= len(date):
        return None
    membri = membri_al(iv, date[i], con_prezzo_valido=False)
    validi = set(membri_al(iv, date[i]))
    mx = C.iloc[i - FINESTRA + 1:i + 1].max()
    scelti, senza_prezzo = [], 0
    for t in membri:
        y = simbolo_yahoo(t)
        if y == "SPY":
            continue
        if t not in validi or y not in C.columns or not (C[y].iat[i] > 0):
            senza_prezzo += 1
            continue
        if C[y].iat[i] <= mx[y] * (1 - CALO_TITOLO) and C[y].iat[e] > 0:
            scelti.append(y)
    if not scelti:
        return {"segnale": str(date[i].date()), "titoli": 0}
    seg = C[scelti].iloc[e:u + 1]
    ultimo = seg.ffill().iloc[-1]                      # chi smette di avere prezzi esce all'ultimo prezzo
    r_tit = (ultimo / seg.iloc[0] - 1).values
    r_spy = float(C["SPY"].iat[u] / C["SPY"].iat[e] - 1)
    rend = np.log(C[scelti + ["SPY"]].iloc[i - VOL:e + 1]).diff()
    paniere = rend[scelti].mean(axis=1)
    peso = min(1.0, float(rend["SPY"].std() / paniere.std())) if paniere.std() > 0 else 1.0
    r_pan = float(np.mean(r_tit))
    quota = len(scelti) / max(1, len(membri) - senza_prezzo - 1)
    r_pess = (len(scelti) * r_pan - quota * senza_prezzo) / (len(scelti) + quota * senza_prezzo)
    out = {"segnale": str(date[i].date()), "ingresso": str(date[e].date()), "uscita": str(date[u].date()),
           "spy_calo": round(float(1 - C["SPY"].iat[i] / C["SPY"].iloc[i - FINESTRA + 1:i + 1].max()), 3),
           "titoli": len(scelti), "membri": len(membri), "senza_prezzo": senza_prezzo,
           "lordo_paniere": round(r_pan, 4), "lordo_spy": round(r_spy, 4), "peso_pari_rischio": round(peso, 3),
           "lordo_pessimista": round(float(r_pess), 4),
           "fallimenti_che_annullano": round(float((r_pan - r_spy) / (1 + r_pan)), 3) if r_pan > r_spy else 0.0}
    for caso, cr in (("A", True), ("B", False)):
        # il paniere: ogni titolo è un'operazione da 1.000 € tassata da sola (nessuna compensazione tra titoli nel caso B)
        pan = float(np.mean([netto(r, cr, ORDINE_TITOLO) for r in r_tit]))
        spy = netto(r_spy, cr, ORDINE_SPY)
        k = min(5, len(scelti))
        cinque = [float(np.mean([netto(r, cr, ORDINE_TITOLO) for r in rng.choice(r_tit, k, replace=False)]))
                  for _ in range(ESTRAZIONI)]
        out[caso] = {"paniere": round(pan, 4), "spy": round(spy, 4), "differenza": round(pan - spy, 4),
                     "pari_rischio": round(peso * pan - spy, 4),
                     "pessimista": round(netto(float(r_pess), cr, ORDINE_TITOLO) - spy, 4),
                     "cinque_mediana": round(float(np.median(cinque)) - spy, 4),
                     "cinque_quota_batte_spy": round(float(np.mean(np.array(cinque) > spy)), 3)}
    return out


def sintesi(ep: list[dict]) -> dict:
    validi = [e for e in ep if e.get("titoli", 0) > 0]
    out = {"episodi": len(ep), "episodi_con_titoli": len(validi)}
    for caso in ("A", "B"):
        for campo in ("differenza", "pari_rischio", "pessimista", "cinque_mediana"):
            x = np.array([e[caso][campo] for e in validi])
            if len(x) == 0:
                continue
            t = float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else None
            out[f"{caso}_{campo}"] = {"media": round(float(x.mean()), 4), "mediana": round(float(np.median(x)), 4),
                                      "vinti": int((x > 0).sum()), "t": round(t, 2) if t is not None else None}
    out["giudizio"] = "non decidibile: troppo pochi episodi" if len(validi) < MIN_EPISODI else (
        "batte SPY" if out.get("A_pari_rischio", {}).get("t") and out["A_pari_rischio"]["t"] >= 2
        and out["B_pessimista"]["media"] > 0 else "non batte SPY")
    return out


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    from desk.azioni_momento import _prezzi
    testo = urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8")
    iv = intervalli(pd.read_csv(io.StringIO(testo)))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    P = _prezzi(sorted(set(iv["ticker"])), "1999-01-01")
    spy = _prezzi(["SPY"], "1999-01-01")["SPY"].dropna()
    P = P.reindex(spy.index)
    P.columns = [simbolo_yahoo(c) for c in P.columns]
    P["SPY"] = spy
    P.index = pd.DatetimeIndex(P.index).tz_localize(None)
    rng = np.random.default_rng(20261223)
    ep = [x for x in (episodio(P, iv, i, rng) for i in segnali(P["SPY"])) if x]
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "episodi": ep, "sintesi": sintesi(ep)}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out["sintesi"], indent=1))


if __name__ == "__main__":  # pragma: no cover
    main()
