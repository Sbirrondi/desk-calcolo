"""Stop automatico, nessuno stop o rilettura simulata della tesi (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-stop-o-rilettura-regole.md` (repo privato). Estende `desk/stop_obiettivi.py`: stesso
campione, ma lo stop scatta sulla chiusura e si vende all'apertura dopo; la rilettura vende solo se il titolo cede anche contro il suo
settore (ETF più correlato nelle 252 sedute prima dell'acquisto). Gira nelle Actions pubbliche (controllo.yml, modo `stop_rilettura`);
i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, membri_al, simbolo_yahoo

FILE = Path("dati/backtest/stop_rilettura.json")
ORIZZONTE, PASSO, STORIA = 252, 21, 252
ORDINE = 1.0 / 1000.0 + 0.0005
ALIQUOTA = 0.26
LIVELLI = (-0.18, -0.30)
QUOTA_PROPRIA = 0.5
SALTO = 0.05
SETTORI = ("XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC")
GRUPPI = {"tutti": (0.0, 99.0), "tranquilli": (0.0, 0.25), "medi": (0.25, 0.50), "volatili": (0.50, 99.0)}
PERIODI = {"2001-2007": ("2001", "2008"), "2008-2012": ("2008", "2013"), "2013-2019": ("2013", "2020"), "2020-2025": ("2020", "2026")}


def uscita(o: np.ndarray, c: np.ndarray, s: np.ndarray, livello: float, rilettura: bool) -> int | None:
    """Seduta di vendita (all'apertura), None se si tiene. o, c, s: apertura, chiusura e settore, con 1 = prezzo d'acquisto."""
    sotto = np.flatnonzero(c <= 1 + livello)
    k = int(sotto[0]) if sotto.size else len(c)
    while k < len(c) - 1:
        if not rilettura or (c[k] <= 1 + livello and c[k] - s[k] <= QUOTA_PROPRIA * livello):
            return k + 1
        k += PASSO
    return None


def valore(prezzo: float) -> float:
    """Resa netta di 1 investito e venduto a `prezzo`: costi dei due ordini, 26% sul guadagno, credito del 26% sulle perdite."""
    return (prezzo - 1 - ORDINE - ORDINE * prezzo) * (1 - ALIQUOTA)


def con_indice(prezzo: float, m: float) -> float:
    """Come `valore`, poi l'incasso compra l'S&P 500, che rende `m` fino alla scadenza."""
    return valore(prezzo) + prezzo * valore(m)


def operazioni(O: pd.DataFrame, C: pd.DataFrame, S: pd.DataFrame, spy: pd.Series, iv: pd.DataFrame, dal: str = "2001-01-01") -> pd.DataFrame:
    R, RS = np.log(C).diff(), np.log(S).diff()
    Ov, Cv, Sv, M = O.to_numpy(), C.to_numpy(), S.to_numpy(), spy.to_numpy()
    colonne = {c: k for k, c in enumerate(C.columns)}
    righe = []
    for i in range(STORIA, len(C) - ORIZZONTE, PASSO):
        giorno = C.index[i]
        if giorno < pd.Timestamp(dal):
            continue
        fr, fs = R.iloc[i - STORIA + 1:i + 1].to_numpy(), RS.iloc[i - STORIA + 1:i + 1].to_numpy()
        buoni = np.flatnonzero(~np.isnan(fs).any(0))
        zs = fs[:, buoni] - fs[:, buoni].mean(0)
        zs /= np.linalg.norm(zs, axis=0)
        for t in membri_al(iv, giorno):
            j = colonne.get(simbolo_yahoo(t))
            if j is None or not Cv[i, j] > 0 or np.isnan(fr[:, j]).sum() > 12:
                continue
            x = np.nan_to_num(fr[:, j])
            vol = float(x.std(ddof=1) * math.sqrt(252))
            if vol <= 0:
                continue
            sett = buoni[int(np.argmax((x - x.mean()) @ zs))]
            fetta = slice(i + 1, i + 1 + ORIZZONTE)
            c = Cv[fetta, j] / Cv[i, j]
            buchi = np.flatnonzero(np.isnan(c))
            n = int(buchi[0]) if buchi.size else len(c)      # prezzi finiti: si esce all'ultima chiusura
            if n < 1:
                continue
            c = c[:n]
            o = Ov[fetta, j][:n] / Cv[i, j]
            o = np.where(o > 0, o, c)
            s = Sv[fetta, sett][:n] / Sv[i, sett]
            m = M[fetta] / M[i]
            fine = float(c[-1])
            coda = m[-1] / m[n - 1]
            riga = {"mese": str(giorno.date())[:7], "vol": vol, "nessuno_p": fine, "nessuno_fermi": valore(fine),
                    "nessuno_indice": con_indice(fine, coda) if n < ORIZZONTE else valore(fine)}
            for lv in LIVELLI:
                for nome, ril in (("stop", False), ("rilettura", True)):
                    k = uscita(o, c, s, lv, ril)
                    r = f"{nome}_{-round(lv * 100)}"
                    p = fine if k is None else float(o[k])
                    riga[f"{r}_p"], riga[f"{r}_uscita"] = p, k is not None
                    riga[f"{r}_fermi"] = valore(p)
                    riga[f"{r}_indice"] = riga["nessuno_indice"] if k is None else con_indice(p, float(m[-1] / m[k - 1]))
            righe.append(riga)
    return pd.DataFrame(righe)


def t_nw(x: np.ndarray, ritardi: int = 12) -> float:
    """t della media con errori di Newey-West: gli acquisti di mesi vicini vivono gli stessi 12 mesi."""
    n = len(x)
    if n <= ritardi + 2:
        return 0.0
    e = x - x.mean()
    v = e @ e / n + 2 * sum((1 - k / (ritardi + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, ritardi + 1))
    return float(x.mean() / math.sqrt(v / n)) if v > 1e-18 else 0.0


def confronta(d: pd.DataFrame, a: str, b: str) -> dict:
    out = {}
    for caso in ("fermi", "indice"):
        x = (d[f"{a}_{caso}"] - d[f"{b}_{caso}"]).groupby(d["mese"]).mean()
        out[caso] = {"differenza": float(x.mean()), "t": t_nw(x.to_numpy()),
                     "periodi": {k: float(x[(x.index >= da) & (x.index < al)].mean()) for k, (da, al) in PERIODI.items()}}
    return out


def segno(c: dict) -> str:
    """meglio, peggio o incerto, con la regola scritta prima: t oltre 2 nei due casi e almeno 3 periodi su 4."""
    for nome, v in (("meglio", 1), ("peggio", -1)):
        if all(x["t"] * v > 2 and sum(p * v > 0 for p in x["periodi"].values()) >= 3 for x in c.values()):
            return nome
    return "incerto"


def asticella(d: pd.DataFrame, stop: str) -> dict:
    """Quota di scelte giuste con cui una rilettura (vendere o tenere, a ogni stop scattato) pareggia le due regole fisse."""
    x = d[d[f"{stop}_uscita"]]
    out = {}
    for caso in ("fermi", "indice"):
        vendi, tieni = x[f"{stop}_{caso}"], x[f"nessuno_{caso}"]
        meglio, peggio = np.maximum(vendi, tieni).mean(), np.minimum(vendi, tieni).mean()
        out[caso] = {"tenere_era_giusto": float((tieni > vendi).mean()), "pareggia_lo_stop": float((vendi.mean() - peggio) / (meglio - peggio)),
                     "pareggia_nessuno_stop": float((tieni.mean() - peggio) / (meglio - peggio))}
    return out


def misure(d: pd.DataFrame, r: str) -> dict:
    lordo = d[f"{r}_p"] * (1 - ORDINE) - 1 - ORDINE
    out = {"media_fermi": float(d[f"{r}_fermi"].mean()), "media_indice": float(d[f"{r}_indice"].mean()),
           "mediana_fermi": float(d[f"{r}_fermi"].median()), "p5_lordo": float(np.percentile(lordo, 5)), "peggiore_lordo": float(lordo.min()),
           "oltre_meta": float((lordo < -0.5).mean()), "oltre_meta_numero": int((lordo < -0.5).sum())}
    if r != "nessuno":
        lv = -int(r.split("_")[1]) / 100
        x = d[d[f"{r}_uscita"]]
        extra = (1 + lv) - x[f"{r}_p"]
        out |= {"quota_uscite": len(x) / len(d), "salto_oltre_5_punti": float((extra > SALTO).mean()), "extra_medio": float(extra.mean()),
                "extra_peggiore": float(extra.max()), "poi_sopra_uscita": float((x["nessuno_p"] > x[f"{r}_p"]).mean())}
    return out


def falliti_che_ribaltano(d: pd.DataFrame, r: str, perdita_uscita: float) -> float:
    """Quota di idee azzerate in più (tenute −100%, vendute a `perdita_uscita`) che annulla il vantaggio di chi non vende."""
    vantaggio = float((d["nessuno_fermi"] - d[f"{r}_fermi"]).mean())
    guadagno = valore(1 - perdita_uscita) - valore(0.0)
    return max(0.0, vantaggio / (vantaggio + guadagno))


def resoconto(d: pd.DataFrame) -> dict:
    out = {}
    for g, (lo, hi) in GRUPPI.items():
        x = d[(d["vol"] >= lo) & (d["vol"] < hi)]
        if x.empty:
            continue
        blocco = {"operazioni": len(x), "regole": {"nessuno": misure(x, "nessuno")}, "confronti": {}, "asticella": {}, "falliti": {}}
        for lv in LIVELLI:
            n = -round(lv * 100)
            s, r = f"stop_{n}", f"rilettura_{n}"
            blocco["regole"] |= {s: misure(x, s), r: misure(x, r)}
            for a, b in ((s, "nessuno"), (r, "nessuno"), (r, s)):
                c = confronta(x, a, b)
                blocco["confronti"][f"{a} contro {b}"] = {**c, "esito": segno(c)}
            blocco["asticella"][s] = asticella(x, s)
            blocco["falliti"] |= {q: falliti_che_ribaltano(x, q, 0.5) for q in (s, r)}
        out[g] = blocco
    return out


def raccomandazione(b: dict, n: int = 18) -> str:
    c, m = b["confronti"], b["regole"]
    if c[f"stop_{n} contro nessuno"]["esito"] != "peggio":
        return "stop automatico"
    if c[f"rilettura_{n} contro stop_{n}"]["esito"] == "meglio" and m[f"rilettura_{n}"]["oltre_meta"] <= 2 / 3 * m["nessuno"]["oltre_meta"]:
        return "rilettura con controllo sul settore"
    return "rilettura come momento di decisione, perdita limitata dalla taglia"


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    from desk.stop_obiettivi import _ohlc

    iv = intervalli(pd.read_csv(io.StringIO(urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8"))))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    O, _, _, C = _ohlc(sorted({simbolo_yahoo(t) for t in iv["ticker"]}), "1999-06-01")
    S = _ohlc(["SPY", *SETTORI], "1999-06-01")[3]
    spy = S["SPY"].dropna()
    O, C, S = (x.reindex(spy.index) for x in (O, C, S))
    C = C.dropna(axis=1, how="all")
    d = operazioni(O[C.columns], C, S[list(SETTORI)], spy, iv)
    ris = resoconto(d)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "titoli_con_prezzo": int(C.shape[1]),
           "titoli_nell_elenco": int(iv["ticker"].nunique()), "dal": str(d["mese"].min()), "al": str(d["mese"].max()), "gruppi": ris,
           "raccomandazione": raccomandazione(ris["tutti"])}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
