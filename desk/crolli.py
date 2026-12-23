"""Dopo un crollo dal prezzo d'acquisto: tenere o passare all'S&P 500, dopo tasse e costi (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-crolli-tenere-o-spostare-regole.md` (repo privato). Acquisti ogni
21 sedute sui membri dell'S&P 500 di quel giorno (elenco fja05680); crollo = prima chiusura del 50/65/80% sotto il
prezzo d'acquisto entro 3 anni; dal crollo si confronta tenere il titolo con venderlo e comprare SPY a 1, 2 e 3 anni.
Caso A: la perdita realizzata vale un credito del 26%; caso B: nessun credito (per un italiano la perdita su azioni
non compensa i guadagni su ETF). Yahoo non ha i titoli falliti: si calcola la quota di fallimenti che ribalterebbe
il risultato. Gira nelle Actions pubbliche (controllo.yml, modo `crolli`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, membri_al, simbolo_yahoo

FILE = Path("dati/backtest/crolli.json")
SOGLIE = (0.50, 0.65, 0.80)
ORIZZONTI = (252, 504, 756)
FINESTRA_CROLLO = 756
PASSO = 21
DISTANZA = 63
ORDINE = 1.0 / 1000.0 + 0.0005
ALIQUOTA = 0.26
CRISI = {"2001-2003": ("2001-01", "2003-03"), "2008-2009": ("2007-10", "2009-06"),
         "2020": ("2020-02", "2020-06"), "2022": ("2022-01", "2022-12")}
GRUPPI = (("tutti", 0.0, 9.0), ("tranquilli", 0.0, 0.25), ("medi", 0.25, 0.50), ("volatili", 0.50, 9.0))


def dopo_tasse(valore: float, costo: float, credito: bool) -> float:
    """Valore finale per 1 di costo fiscale `costo`: 26% sul guadagno, credito del 26% sulla perdita nel caso A."""
    g = valore - costo
    if g >= 0:
        return valore - ALIQUOTA * g
    return valore + (ALIQUOTA * -g if credito else 0.0)


def confronto(c_titolo: np.ndarray, c_spy: np.ndarray, prezzo_acquisto: float) -> dict:
    """c_titolo, c_spy: chiusure dal giorno del crollo (incluso) all'orizzonte. Valori per 1 investito all'acquisto."""
    v = c_titolo[0] / prezzo_acquisto                          # quanto resta il giorno del crollo
    validi = np.flatnonzero(~np.isnan(c_titolo))
    ultimo = int(validi[-1])
    f = c_titolo[ultimo] / prezzo_acquisto                     # tenere: si vende all'ultimo prezzo (orizzonte o fine)
    recupero = bool(np.nanmax(c_titolo[1:]) >= prezzo_acquisto) if len(c_titolo) > 1 else False
    r_spy = c_spy[-1] / c_spy[0]
    out = {"recupero": recupero, "rimasto": float(v)}
    for caso, credito in (("A", True), ("B", False)):
        tenere = dopo_tasse(f, 1.0, credito) - ORDINE
        perdita = (1.0 - v) * ALIQUOTA if credito else 0.0      # vendita al crollo
        spy_finale = dopo_tasse(v * r_spy, v, credito)
        spostare = spy_finale + perdita - 2 * ORDINE
        out[f"tenere_{caso}"] = float(tenere)
        out[f"spostare_{caso}"] = float(spostare)
        out[f"zero_{caso}"] = float(dopo_tasse(0.0, 1.0, credito))  # se il titolo fosse fallito
    return out


def eventi(C: pd.DataFrame, iv, soglie=SOGLIE, orizzonti=ORIZZONTI) -> list[dict]:
    rend = np.log(C).diff()
    vol = rend.rolling(252, min_periods=240).std() * math.sqrt(252)
    spy = C["SPY"].values
    date = C.index
    n = len(date)
    ultimo_crollo: dict[tuple, int] = {}
    out = []
    for i in range(252, n - 1, PASSO):
        for t in membri_al(iv, date[i]):
            y = simbolo_yahoo(t)
            if y not in C.columns or y == "SPY":
                continue
            c = C[y].values
            c0, v0 = c[i], vol[y].iat[i]
            if not (c0 > 0) or not (v0 > 0):
                continue
            fin = c[i + 1:i + 1 + FINESTRA_CROLLO]
            for d in soglie:
                sotto = np.flatnonzero(fin <= c0 * (1 - d))
                if not sotto.size:
                    continue
                k = i + 1 + int(sotto[0])
                if k - ultimo_crollo.get((y, d), -10 ** 9) <= DISTANZA:
                    continue
                ultimo_crollo[(y, d)] = k
                for h in orizzonti:
                    if k + h >= n:
                        continue
                    ct = c[k:k + h + 1].copy()
                    buchi = np.flatnonzero(np.isnan(ct))
                    if buchi.size:
                        ct[buchi[0]:] = np.nan
                    e = confronto(ct, spy[k:k + h + 1], c0)
                    out.append({"ticker": y, "soglia": d, "orizzonte": h, "acquisto": str(date[i].date()),
                                "crollo": str(date[k].date()), "vol": float(v0), **e})
    return out


def _t(diff: pd.Series, mesi: pd.Series) -> float:
    g = diff.groupby(mesi).mean()
    if len(g) < 3 or g.std(ddof=1) == 0:
        return float("nan")
    return float(g.mean() / (g.std(ddof=1) / math.sqrt(len(g))))


def sintesi(ev: list[dict]) -> dict:
    if not ev:
        return {}
    d = pd.DataFrame(ev)
    res = {}
    for s in sorted(d["soglia"].unique()):
        for h in sorted(d["orizzonte"].unique()):
            for nome, lo, hi in GRUPPI:
                x = d[(d["soglia"] == s) & (d["orizzonte"] == h) & (d["vol"] >= lo) & (d["vol"] < hi)]
                if x.empty:
                    continue
                mesi = x["crollo"].str[:7]
                r = {"eventi": int(len(x)), "titoli": int(x["ticker"].nunique()),
                     "quota_recupero": round(float(x["recupero"].mean()), 3)}
                for caso in ("A", "B"):
                    diff = x[f"tenere_{caso}"] - x[f"spostare_{caso}"]
                    t = _t(diff, mesi)
                    mt, ms = float(x[f"tenere_{caso}"].mean()), float(x[f"spostare_{caso}"].mean())
                    z = float(x[f"zero_{caso}"].iloc[0])
                    soglia_fallimenti = (mt - ms) / (mt - z) if mt > ms and mt > z else 0.0
                    if len(x) < 20:
                        giudizio = "eventi insufficienti"
                    elif diff.mean() > 0 and t >= 2:
                        giudizio = "tenere"
                    elif diff.mean() < 0 and t <= -2:
                        giudizio = "spostare"
                    else:
                        giudizio = "indifferente"
                    r[caso] = {"tenere_media": round(mt, 4), "spostare_media": round(ms, 4),
                               "tenere_mediana": round(float(x[f"tenere_{caso}"].median()), 4),
                               "spostare_mediana": round(float(x[f"spostare_{caso}"].median()), 4),
                               "differenza_media": round(float(diff.mean()), 4),
                               "t": round(t, 2) if not math.isnan(t) else None,
                               "quota_tenere_vince": round(float((diff > 0).mean()), 3),
                               "fallimenti_che_ribaltano": round(float(soglia_fallimenti), 3),
                               "giudizio": giudizio}
                res[f"crollo_{int(s * 100)}_anni_{h // 252}_{nome}"] = r
    return res


def per_crisi(ev: list[dict], soglia: float, orizzonte: int, caso: str = "A") -> dict:
    """Quanto pesano le crisi di mercato: episodi indipendenti (mesi di crollo distinti), resto senza ogni crisi."""
    d = pd.DataFrame(ev)
    d = d[(d["soglia"] == soglia) & (d["orizzonte"] == orizzonte)]
    if d.empty:
        return {}
    d = d.assign(mese=d["crollo"].str[:7], diff=d[f"tenere_{caso}"] - d[f"spostare_{caso}"])

    def riga(x: pd.DataFrame) -> dict:
        if x.empty:
            return {"eventi": 0}
        t = _t(x["diff"], x["mese"])
        return {"eventi": int(len(x)), "mesi_distinti": int(x["mese"].nunique()),
                "differenza_media": round(float(x["diff"].mean()), 4),
                "differenza_mediana": round(float(x["diff"].median()), 4),
                "t": round(t, 2) if not math.isnan(t) else None}

    out = {"tutto": riga(d)}
    dentro = pd.Series(False, index=d.index)
    for nome, (a, b) in CRISI.items():
        m = (d["mese"] >= a) & (d["mese"] <= b)
        dentro |= m
        out[f"solo_{nome}"] = riga(d[m])
        out[f"senza_{nome}"] = riga(d[~m])
    out["fuori_da_tutte_le_crisi"] = riga(d[~dentro])
    out["per_anno"] = {str(k): round(float(v), 4) for k, v in d.groupby(d["mese"].str[:4])["diff"].mean().items()}
    out["episodi_per_anno"] = {str(k): int(v) for k, v in d.groupby(d["mese"].str[:4]).size().items()}
    return out


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    from desk.azioni_momento import _prezzi
    testo = urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8")
    iv = intervalli(pd.read_csv(io.StringIO(testo)))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    P = _prezzi(sorted(set(iv["ticker"])), "1999-06-01")
    spy = _prezzi(["SPY"], "1999-06-01")["SPY"].dropna()
    P = P.reindex(spy.index)
    P.columns = [simbolo_yahoo(c) for c in P.columns]
    P["SPY"] = spy
    P.index = pd.DatetimeIndex(P.index).tz_localize(None)
    ev = eventi(P, iv)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"),
           "titoli_con_prezzo": int(P.notna().any().sum()), "eventi": len(ev), "sintesi": sintesi(ev),
           "crisi": {f"crollo_{int(s * 100)}_anni_{h // 252}": per_crisi(ev, s, h) for s in SOGLIE for h in ORIZZONTI}}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out["sintesi"].items():
        if k.endswith("_tutti") or k.endswith("_volatili"):
            print(k, v["eventi"], v["quota_recupero"], v["A"]["differenza_media"], v["A"]["t"], v["B"]["differenza_media"])


if __name__ == "__main__":  # pragma: no cover
    main()
