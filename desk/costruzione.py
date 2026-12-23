"""Quanto mettere su ogni idea: taglia uguale, per volatilità, con tetto per scommessa comune (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-costruzione-portafoglio-regole.md` (repo privato). Idee estratte a sorte dai
membri dell'S&P 500 di allora, uguali per ogni regola, sparse o a grappoli. Gira nelle Actions pubbliche (controllo.yml, modo
`costruzione`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import (
    URL_INTERVALLI,
    _tassa_anno,
    intervalli,
    membri_al,
    simbolo_yahoo,
)

FILE = Path("dati/backtest/costruzione.json")
PASSO, TENUTA, STORIA, SETTIMANE = 21, 252, 250, 104
POSTI, NUOVE, CANDIDATI, VICINI, PASSI_GUIDA = 15, 2, 30, 20, 6
TAGLIA, TAGLIA_MIN, VOL_BASE = 1000.0, 300.0, 0.25
ORDINE, SCARTO = 3.0, 0.0005
T_GIORNO, T_SETTIMANA, MASSIMO_COMUNE = 5.0, 2.0, 2
SEQUENZE = 300
REGOLE = {"uguale": (False, False), "volatilita": (True, False), "tetto": (False, True), "volatilita_e_tetto": (True, True)}
SCENARI = ("sparso", "grappoli")
PERIODI = {"tutto": ("2001", "2027"), "2001-2007": ("2001", "2008"), "2008-2012": ("2008", "2013"), "2013-2019": ("2013", "2020"),
           "2020-2026": ("2020", "2027")}
FORZE = {"petrolio": ("CL=F", 1, False), "tassi": ("TLT", -1, False), "euro": ("EURUSD=X", 1, False), "bitcoin": ("BTC-USD", 1, False),
         "chip": ("SMH", 1, True)}


def _via(x: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Toglie media e mercato da ogni colonna."""
    a = np.column_stack([np.ones(len(m)), m])
    return x - a @ np.linalg.lstsq(a, x, rcond=None)[0]


def t_parziale(Y: np.ndarray, m: np.ndarray, f: np.ndarray) -> np.ndarray:
    """t della forza `f` in Y = a + b·mercato + c·forza, una colonna di Y alla volta."""
    fr, yr = _via(f[:, None], m)[:, 0], _via(Y, m)
    ff = float(fr @ fr)
    if ff < 1e-12:
        return np.zeros(Y.shape[1])
    c = fr @ yr / ff
    e = yr - np.outer(fr, c)
    var = (e ** 2).sum(0) / (len(m) - 3)
    return np.divide(c, np.sqrt(var / ff), out=np.zeros_like(c), where=var > 1e-14)


def prepara(C: pd.DataFrame, F: pd.DataFrame, iv: pd.DataFrame, dal: str = "2001-01-01") -> list[dict]:
    """Per ogni data d'ingresso: titoli ammessi, volatilità, verso su ogni forza, residui (per i grappoli)."""
    R = np.log(C).diff()
    G = np.log(F).diff()
    Cw, Fw = C.resample("W-FRI").last(), F.resample("W-FRI").last()
    Rw, Gw = np.log(Cw).diff(), np.log(Fw).diff()
    colonne = {c: k for k, c in enumerate(C.columns)}
    out = []
    for i in range(STORIA + 1, len(C) - 1, PASSO):
        giorno = C.index[i]
        if giorno < pd.Timestamp(dal):
            continue
        nomi = [y for t in membri_al(iv, giorno) if (y := simbolo_yahoo(t)) in colonne]
        fin = R.iloc[i - STORIA + 1:i + 1]
        nomi = [y for y in nomi if fin[y].notna().sum() >= STORIA - 5 and C[y].iat[i] > 0]
        if len(nomi) < CANDIDATI:
            continue
        Y, m = fin[nomi].fillna(0).to_numpy(), G["SPY"].iloc[i - STORIA + 1:i + 1].fillna(0).to_numpy()
        j = Rw.index.searchsorted(giorno, side="right")  # solo settimane già finite
        Yw, Mw = Rw[nomi].iloc[max(0, j - SETTIMANE):j], Gw["SPY"].iloc[max(0, j - SETTIMANE):j]
        versi = np.zeros((len(nomi), len(FORZE)), dtype=np.int8)
        for k, (simbolo, segno, meno) in enumerate(FORZE.values()):
            if simbolo not in F:
                continue
            f, fw = G[simbolo].iloc[i - STORIA + 1:i + 1], Gw[simbolo].iloc[max(0, j - SETTIMANE):j]
            if f.notna().sum() < STORIA - 15 or fw.notna().sum() < 45:
                continue
            f, fw = f.fillna(0).to_numpy(), fw.fillna(0).to_numpy()
            tg = segno * t_parziale(Y, m, f - m if meno else f)
            ts = segno * t_parziale(Yw.fillna(0).to_numpy(), Mw.fillna(0).to_numpy(), fw - Mw.fillna(0).to_numpy() if meno else fw)
            ok = (np.abs(tg) >= T_GIORNO) & (np.abs(ts) >= T_SETTIMANA) & (tg * ts > 0)
            versi[ok, k] = np.sign(tg[ok])
        res = _via(Y, m)
        res /= np.linalg.norm(res, axis=0) + 1e-12
        out.append({"i": i, "nomi": np.array([colonne[y] for y in nomi]), "vol": Y.std(0, ddof=1) * math.sqrt(252), "versi": versi,
                    "res": res.astype(np.float32)})
    return out


def flusso(passi: list[dict], scenario: str, rng: np.random.Generator) -> list[np.ndarray]:
    """Per ogni data, i candidati in ordine (posizioni dentro `nomi`): non dipendono dalla regola."""
    out, guida = [], None
    for n, p in enumerate(passi):
        caso = rng.permutation(len(p["nomi"]))[:CANDIDATI]
        if scenario == "grappoli":
            dove = np.flatnonzero(p["nomi"] == guida)
            if n % PASSI_GUIDA == 0 or not dove.size:
                dove = np.array([rng.integers(len(p["nomi"]))])
                guida = p["nomi"][dove[0]]
            vicini = rng.permutation(np.argsort(-(p["res"].T @ p["res"][:, dove[0]]))[:VICINI])
            misti = [x for coppia in zip(vicini, caso) for x in coppia]
            caso = np.array(list(dict.fromkeys([*misti, *caso]))[:CANDIDATI])
        out.append(caso)
    return out


def simula(P: np.ndarray, anni: np.ndarray, passi: list[dict], candidati: list[np.ndarray], per_vol: bool, tetto: bool) -> dict:
    """P: prezzi (sedute × titoli) senza buchi interni. Guadagni giornalieri prima delle tasse, tasse per anno, idee."""
    pnl, investito = np.zeros(len(P)), np.zeros(len(P))
    aperte: list[tuple[int, int]] = []  # (titolo, seduta di uscita)
    realizzi: dict[int, float] = {}
    idee, saltate = [], 0
    for p, cand in zip(passi, candidati):
        i = p["i"]
        aperte = [a for a in aperte if a[1] > i]
        dove = {t: k for k, t in enumerate(p["nomi"])}
        conta = np.zeros((2, len(FORZE)), dtype=int)
        for t, _ in aperte:
            if t in dove:
                v = p["versi"][dove[t]]
                conta[0] += v > 0
                conta[1] += v < 0
        nuove, presi = 0, {a[0] for a in aperte}
        for k in cand:
            if nuove >= NUOVE or len(aperte) >= POSTI:
                break
            t = int(p["nomi"][k])
            if t in presi:
                continue
            v = p["versi"][k]
            if tetto and (((v > 0) & (conta[0] >= MASSIMO_COMUNE)) | ((v < 0) & (conta[1] >= MASSIMO_COMUNE))).any():
                saltate += 1
                continue
            taglia = float(np.clip(TAGLIA * VOL_BASE / p["vol"][k], TAGLIA_MIN, TAGLIA)) if per_vol else TAGLIA
            c = P[i:i + 1 + TENUTA, t]
            buchi = np.flatnonzero(np.isnan(c))
            fine = int(buchi[0]) - 1 if buchi.size else len(c) - 1
            if fine < 1:
                continue
            valore = taglia * c[:fine + 1] / c[0]
            costo_su, costo_giu = ORDINE + SCARTO * taglia, ORDINE + SCARTO * valore[-1]
            pnl[i + 1:i + fine + 1] += np.diff(valore)
            pnl[i + 1] -= costo_su
            pnl[i + fine] -= costo_giu
            investito[i + 1:i + fine + 1] += taglia
            netto = float(valore[-1] - taglia - costo_su - costo_giu)
            finita = i + TENUTA < len(P) or buchi.size > 0  # le idee ancora aperte alla fine non pagano tasse
            if finita:
                a = int(anni[i + fine])
                realizzi[a] = realizzi.get(a, 0.0) + netto
                idee.append(netto)
            aperte.append((t, i + fine))
            presi.add(t)
            conta[0] += v > 0
            conta[1] += v < 0
            nuove += 1
    tasse, riporti = {}, []
    for a in range(int(anni[0]), int(anni[-1]) + 1):
        tasse[a], riporti = _tassa_anno(realizzi.get(a, 0.0), riporti, a)
    return {"pnl": pnl, "investito": investito, "tasse": tasse, "idee": np.array(idee), "saltate": saltate}


def misure(s: dict, anni: np.ndarray, dal: int, al: int) -> dict | None:
    sel = (anni >= dal) & (anni < al) & (s["investito"] > 0)
    if sel.sum() < 252:
        return None
    x, medio = s["pnl"][sel], float(s["investito"][sel].mean())
    tassa = sum(v for a, v in s["tasse"].items() if dal <= a < al)
    netto = (x.sum() - tassa) / len(x)
    cum = np.concatenate([[0.0], np.cumsum(x)])
    return {"rendimento": netto * 252 / medio, "sharpe": netto / x.std() * math.sqrt(252),
            "perdita_massima": float((cum - np.maximum.accumulate(cum)).min()) / medio, "investito": medio}


def prova(C: pd.DataFrame, F: pd.DataFrame, iv: pd.DataFrame, sequenze: int = SEQUENZE) -> dict:
    C = C.ffill(limit=5)
    F = F.ffill(limit=5)
    passi, P, anni = prepara(C, F, iv), C.to_numpy(), C.index.year.to_numpy()
    risultati = {}
    for n_sc, scenario in enumerate(SCENARI):
        righe = {r: [] for r in REGOLE}
        for q in range(sequenze):
            cand = flusso(passi, scenario, np.random.default_rng([2026, n_sc, q]))
            for r, (vol, tetto) in REGOLE.items():
                s = simula(P, anni, passi, cand, vol, tetto)
                righe[r].append({"periodi": {k: misure(s, anni, int(a), int(b)) for k, (a, b) in PERIODI.items()}, "saltate": s["saltate"],
                                 "oltre_meta": float((s["idee"] < -TAGLIA / 2).mean()), "idee": len(s["idee"]),
                                 "p5_idea": float(np.percentile(s["idee"], 5))})
        risultati[scenario] = riassumi(righe)
    return {"passi": len(passi), "sequenze": sequenze, "scenari": risultati, "verdetto": verdetto(risultati)}


def riassumi(righe: dict[str, list[dict]]) -> dict:
    out = {}
    for r, vv in righe.items():
        periodi = {}
        for k in PERIODI:
            coppie = [(a["periodi"][k], b["periodi"][k]) for a, b in zip(vv, righe["uguale"]) if a["periodi"][k] and b["periodi"][k]]
            if not coppie:
                continue
            campi = ("rendimento", "sharpe", "perdita_massima", "investito")
            periodi[k] = {**{c: float(np.median([a[c] for a, _ in coppie])) for c in campi},
                          **{f"d_{c}": float(np.median([a[c] - b[c] for a, b in coppie])) for c in campi[:3]},
                          "meglio": float(np.mean([a["sharpe"] > b["sharpe"] for a, b in coppie]))}
        out[r] = {"periodi": periodi, **{c: float(np.mean([v[c] for v in vv])) for c in ("oltre_meta", "p5_idea", "idee", "saltate")}}
    return out


def verdetto(ris: dict) -> dict:
    out = {}
    for r in REGOLE:
        if r == "uguale":
            continue
        per = {}
        for sc, tab in ris.items():
            p = tab[r]["periodi"]
            t = p["tutto"]
            per[sc] = {"sharpe": t["d_sharpe"] >= 0.05, "perdita": t["d_perdita_massima"] >= 0.02, "rendimento": t["d_rendimento"] >= -0.003,
                       "periodi": sum(p[k]["d_sharpe"] > 0 for k in p if k != "tutto") >= 3}
        out[r] = {"scenari": per, "chiaramente_migliore": all(all(x.values()) for x in per.values())}
    return out


def spy_info(spy: pd.Series) -> dict:
    x = spy.pct_change().dropna()
    x = x[x.index >= "2001"]
    cum = np.concatenate([[0.0], np.cumsum(x.to_numpy())])
    return {"rendimento_dopo_26": float(x.mean() * 252 * (1 - 0.26)), "sharpe_dopo_26": float(x.mean() * 0.74 / x.std() * math.sqrt(252)),
            "perdita_massima": float((cum - np.maximum.accumulate(cum)).min())}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    from desk.stop_obiettivi import _ohlc

    iv = intervalli(pd.read_csv(io.StringIO(urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8"))))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    C = _ohlc(sorted({simbolo_yahoo(t) for t in iv["ticker"]}), "1999-06-01")[3]
    F = _ohlc(["SPY", *(v[0] for v in FORZE.values())], "1999-06-01")[3]
    spy = F["SPY"].dropna()
    C, F = C.reindex(spy.index).dropna(axis=1, how="all"), F.where(F > 0).ffill(limit=5).reindex(spy.index)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "titoli_con_prezzo": int(C.shape[1]),
           "titoli_nell_elenco": int(iv["ticker"].nunique()), "forze_dal": {k: str(F[v[0]].first_valid_index())[:10] for k, v in FORZE.items()},
           "sp500": spy_info(spy), **prova(C, F, iv)}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
