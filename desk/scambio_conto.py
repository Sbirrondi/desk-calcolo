"""Vendere una posizione per un'idea quando migliora la resa tipica del conto intero (resa attesa − metà varianza), o non scambiare mai.

Regole scritte prima in `analisi/claude/2026-12-24-scambio-conto-intero-regole.md` (repo privato). Conti generici estratti a sorte dai
membri dell'S&P 500 di allora. Gira nelle Actions pubbliche (controllo.yml, modo `scambio_conto`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, membri_al, simbolo_yahoo

FILE = Path("dati/backtest/scambio_conto.json")
PASSO, DURATA, SETTIMANE = 63, 756, 104
POSTI, IDEE, CAPITALE = 8, 6, 10_000.0
ORDINE, SCARTO, TASSA = 3.0, 0.0005, 0.26
MERCATO, ANNI_TENUTA, MULTIPLO = 0.08, 2.0, 2.0
CONTI = 100
TIPI, MODI = ("concentrato", "sparso"), ("mai", "regola", "caso", "sp500")
PERIODI = {"2001-2007": (2001, 2008), "2008-2012": (2008, 2013), "2013-2018": (2013, 2019), "2019-2023": (2019, 2024)}


def prepara(C: pd.DataFrame, spy: pd.Series, tasso: pd.Series, iv: pd.DataFrame, dal: str = "2001-01-01") -> dict[int, dict]:
    """Per ogni data di decisione: titoli ammessi, resa attesa, rendimenti settimanali centrati, volatilità. SPY è l'ultima colonna."""
    X = C.assign(**{"§SPY": spy})
    W = X.resample("W-FRI").last().pct_change(fill_method=None)
    colonne = {c: k for k, c in enumerate(C.columns)}
    out = {}
    for i in range(0, len(C) - 1, PASSO):
        g = C.index[i]
        j = W.index.searchsorted(g, side="right")  # solo settimane finite
        if g < pd.Timestamp(dal) or j < SETTIMANE + 1:
            continue
        w = W.iloc[j - SETTIMANE:j]
        buoni = w.notna().sum() >= SETTIMANE - 4
        nomi = [colonne[y] for t in membri_al(iv, g) if (y := simbolo_yahoo(t)) in colonne and buoni[y] and C[y].iat[i] > 0]
        if len(nomi) < 60:
            continue
        w = w.fillna(0.0).to_numpy()
        w = w - w.mean(0)
        m = w[:, -1]
        beta = 0.67 * (w.T @ m) / (m @ m) + 0.33
        r = float(tasso.iat[i])
        mu = r + beta * (MERCATO - r)
        out[i] = {"nomi": np.array(nomi), "mu": mu, "w": w * math.sqrt(52 / (len(w) - 1)), "vol": np.sqrt((w ** 2).sum(0) * 52 / (len(w) - 1))}
    return out


def estrai(p: dict, tipo: str, rng: np.random.Generator) -> np.ndarray:
    nomi = p["nomi"]
    if tipo == "sparso":
        return rng.permutation(nomi)[:POSTI]
    v = p["vol"][nomi]
    guida = rng.choice(nomi[v >= np.quantile(v, 2 / 3)])
    altri = nomi[(v >= np.median(v)) & (nomi != guida)]
    m = p["w"][:, -1]
    res = p["w"][:, np.append(altri, guida)]
    res = res - np.outer(m, m @ res / (m @ m))
    res = res / (np.linalg.norm(res, axis=0) + 1e-12)
    return np.append(guida, altri[np.argsort(-(res[:, -1] @ res[:, :-1]))[:POSTI - 1]])


def costo_scambio(v: float, carico: float, riporto: float) -> tuple[float, float]:
    """(costi dei due ordini, tassa da pagare subito)."""
    costi = 2 * (ORDINE + SCARTO * v)
    return costi, TASSA * max(0.0, v - ORDINE - SCARTO * v - carico - riporto)


def migliore(p: dict, tit: np.ndarray, val: np.ndarray, car: np.ndarray, riporto: float, idee: np.ndarray) -> tuple[int, int] | None:
    """La coppia (posto, idea) che alza di più la resa tipica del conto oltre il doppio del costo annuo, o None."""
    tot = val.sum()
    peso = val / tot
    libro = p["w"][:, tit] @ peso
    base = float(peso @ p["mu"][tit] - libro @ libro / 2)
    scelta, meglio = None, 0.0
    for a in np.flatnonzero(val > 0):
        costi, tassa = costo_scambio(val[a], car[a], riporto)
        soglia = MULTIPLO * (costi / ANNI_TENUTA + MERCATO * tassa) / tot
        nuovi = libro[:, None] + peso[a] * (p["w"][:, idee] - p["w"][:, [tit[a]]])
        tip = peso @ p["mu"][tit] + peso[a] * (p["mu"][idee] - p["mu"][tit[a]]) - (nuovi ** 2).sum(0) / 2
        b = int(tip.argmax())
        utile = float(tip[b]) - base - soglia
        if utile >= 0 and (scelta is None or utile > meglio):
            scelta, meglio = (int(a), int(idee[b])), utile
    return scelta


def simula(P: np.ndarray, passi: dict[int, dict], inizio: int, titoli: np.ndarray, idee: dict[int, np.ndarray], modo: str,
           scambi_regola: list | None = None, rng: np.random.Generator | None = None) -> dict:
    """P: prezzi (sedute × titoli, SPY ultima). Ritorna ricchezza finale netta, curva e scambi fatti [(seduta, posto)]."""
    spy = P.shape[1] - 1
    tit = np.array(titoli, dtype=int)
    val = np.full(POSTI, CAPITALE / POSTI)
    car, riporto, scambi, curva = val.copy(), 0.0, [], [np.array([CAPITALE])]
    fine = inizio + DURATA
    fatti = {i: a for i, a in scambi_regola or []}
    i = inizio
    while i < fine:
        nuovo = None
        if i > inizio and i - 1 in passi:  # deciso alla chiusura di ieri
            p, liberi = passi[i - 1], np.array([t for t in idee[i - 1] if t not in tit], dtype=int)
            if modo == "regola" and len(liberi) and (tit != spy).any():
                ieri = val * np.where(np.isfinite(P[i - 1, tit]), P[i - 1, tit] / P[i, tit], 1.0)
                nuovo = migliore(p, tit, ieri, car, riporto, liberi)
            elif modo == "caso" and i in fatti and len(liberi):
                nuovo = int(rng.integers(POSTI)), int(rng.choice(liberi))
            elif modo == "sp500" and i in fatti and tit[fatti[i]] != spy:
                nuovo = fatti[i], spy
            if nuovo:
                a, b = nuovo
                if np.isfinite(P[i, b]):
                    costi, tassa = costo_scambio(val[a], car[a], riporto)
                    guadagno = val[a] - ORDINE - SCARTO * val[a] - car[a]
                    riporto = max(0.0, riporto - guadagno)
                    val[a] -= costi + tassa
                    tit[a], car[a] = b, val[a]
                    scambi.append((i, a))
        # tenuta fino alla prossima decisione; chi perde il prezzo passa a SPY all'ultimo prezzo
        prossimo = min([k + 1 for k in range(i, fine) if k in passi and k + 1 > i][:1] or [fine])
        prossimo = min(max(prossimo, i + 1), fine)
        tratto = np.zeros((prossimo - i, POSTI))
        for a in range(POSTI):
            c = P[i:prossimo + 1, tit[a]] / P[i, tit[a]]
            buco = np.flatnonzero(~np.isfinite(c))
            if buco.size:
                k = int(buco[0])
                c = np.concatenate([c[:k], c[k - 1] * P[i + k:prossimo + 1, spy] / P[i + k - 1, spy]])
                tit[a] = spy
            tratto[:, a] = val[a] * c[1:]
        curva.append(tratto.sum(1))
        val = tratto[-1].copy()
        i = prossimo
    guadagno = float(val.sum() - POSTI * ORDINE - SCARTO * val.sum() - car.sum() - riporto)
    finale = float(val.sum() - POSTI * ORDINE - SCARTO * val.sum() - TASSA * max(0.0, guadagno))
    c = np.concatenate(curva)
    return {"finale": finale / CAPITALE, "vol": float(np.diff(np.log(c)).std() * math.sqrt(252)),
            "perdita_massima": float((c / np.maximum.accumulate(c)).min() - 1), "scambi": scambi}


def t_sovrapposto(x: np.ndarray, ritardi: int) -> float:
    """t della media con correzione di Newey-West."""
    e = x - x.mean()
    n = len(x)
    v = e @ e / n + sum(2 * (1 - k / (ritardi + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, min(ritardi, n - 1) + 1))
    return float(x.mean() / math.sqrt(v / n)) if v > 0 else 0.0


def prova(C: pd.DataFrame, spy: pd.Series, tasso: pd.Series, iv: pd.DataFrame, conti: int = CONTI) -> dict:
    C = C.ffill(limit=5)
    passi = prepara(C, spy, tasso, iv)
    P = np.column_stack([C.to_numpy(), spy.to_numpy()])
    # una data di decisione serve solo se il giorno dopo si può operare; le partenze comprano alla chiusura dopo
    partenze = [i for i in passi if i + 1 + DURATA < len(P)]
    ris = {}
    for n, tipo in enumerate(TIPI):
        righe = []
        for i0 in partenze:
            for q in range(conti):
                rng = np.random.default_rng([2026, 1224, n, i0, q])
                tit = estrai(passi[i0], tipo, rng)
                if not np.isfinite(P[i0 + 1, tit]).all():
                    continue
                idee = {i: rng.permutation(p["nomi"])[:IDEE] for i, p in passi.items() if i0 < i < i0 + 1 + DURATA}
                r = {m: None for m in MODI}
                r["mai"] = simula(P, passi, i0 + 1, tit, idee, "mai")
                r["regola"] = simula(P, passi, i0 + 1, tit, idee, "regola")
                for m in ("caso", "sp500"):
                    r[m] = simula(P, passi, i0 + 1, tit, idee, m, r["regola"]["scambi"], rng)
                for m, s in r.items():
                    righe.append({"data": C.index[i0], "conto": q, "modo": m, **{k: s[k] for k in ("finale", "vol", "perdita_massima")},
                                  "scambi": len(s["scambi"])})
        ris[tipo] = riassumi(pd.DataFrame(righe))
    return {"partenze": len(partenze), "conti_per_data": conti, "tipi": ris, "verdetto": verdetto(ris["concentrato"])}


def riassumi(d: pd.DataFrame) -> dict:
    anni = DURATA / 252
    d = d.assign(crescita=np.log(d["finale"]) / anni)
    per_data = d.pivot_table(index="data", columns="modo", values=["crescita", "finale"], aggfunc="mean")
    out = {"modi": {}, "contro": {}}
    for m, g in d.groupby("modo"):
        out["modi"][m] = {"crescita_tipica": float(math.expm1(g["crescita"].mean())), "media": float(g["finale"].mean() ** (1 / anni) - 1),
                          "mediana": float(g["finale"].median() ** (1 / anni) - 1), "in_perdita": float((g["finale"] < 1).mean()),
                          "peggior_5pc": float(g["finale"].quantile(0.05) - 1), "vol": float(g["vol"].median()),
                          "perdita_massima": float(g["perdita_massima"].median()), "scambi": float(g["scambi"].mean())}
    c, f = per_data["crescita"], per_data["finale"]
    for altro in ("mai", "caso", "sp500"):
        x = c["regola"] - c[altro]
        out["contro"][altro] = {
            "crescita": float(x.mean()), "t": t_sovrapposto(x.to_numpy(), math.ceil(DURATA / PASSO)),
            "media": float(f["regola"].mean() ** (1 / anni) - f[altro].mean() ** (1 / anni)),
            "periodi": {k: float(y.mean()) for k, (a, b) in PERIODI.items() if len(y := x[(x.index.year >= a) & (x.index.year < b)])}}
    return out


def verdetto(t: dict) -> dict:
    m, k = t["contro"]["mai"], t["contro"]["caso"]
    v = {"crescita_t2": m["crescita"] > 0 and m["t"] >= 2, "tre_periodi": sum(x > 0 for x in m["periodi"].values()) >= 3,
         "media": m["media"] >= -0.005, "batte_il_caso": k["crescita"] > 0}
    return {**v, "passa": all(v.values())}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    from desk.stop_obiettivi import _ohlc

    iv = intervalli(pd.read_csv(io.StringIO(urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8"))))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    C = _ohlc(sorted({simbolo_yahoo(t) for t in iv["ticker"]}), "1998-06-01")[3]
    F = _ohlc(["SPY", "^IRX"], "1998-06-01")[3]
    spy = F["SPY"].dropna()
    tasso = (F["^IRX"].reindex(spy.index).ffill().bfill() / 100)
    C = C.reindex(spy.index).dropna(axis=1, how="all")
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "titoli_con_prezzo": int(C.shape[1]),
           "titoli_nell_elenco": int(iv["ticker"].nunique()), "tasso_ultimo": float(tasso.iloc[-1]), **prova(C, spy, tasso, iv)}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
