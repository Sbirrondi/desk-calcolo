"""Divari macro: il verso delle previsioni del desk contro il passato, nello stesso stato (24/12/2026).

Regola scritta prima della prova in `analisi/claude/2026-12-24-divari-macro-regole.md`: stati, orizzonti e soglie non si
cambiano qui senza scriverlo come prova nuova.

- Stato A, «la Fed alza e il mercato prezza altri rialzi»: l'ultima mossa della Fed è un rialzo di non più di 100 giorni prima e il
  Treasury a 2 anni sta almeno 0,25 punti sopra il limite alto dell'obiettivo.
- Stato B, «volatilità prezzata molto sotto quella vista»: VIX almeno 4 punti sotto la volatilità delle ultime 21 sedute.
- Stato C, «la paura è appena rientrata»: VIX sceso di almeno il 40% in 21 sedute e S&P sopra la media a 200.

`scarica` gira solo dalle Actions del repo pubblico (FRED_API_KEY nei segreti; la chiave non finisce mai in un file, in un
log o in un errore). `prova` non usa la rete.
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
from bisect import bisect_right
from datetime import date, datetime, timezone
from pathlib import Path

from .regime_storico import FRED, _http

CARTELLA = Path("dati/divari_macro")
# le ultime tre servono a misurare gli errori delle previsioni di fine anno (calcoli/2026-12-24-previsioni-2027)
SERIE_FRED = ("DGS2", "DFEDTAR", "DFEDTARU", "DGS10", "DCOILBRENTEU", "DEXUSEU")
SERIE_YAHOO = {"SPX": "^GSPC", "VIX": "^VIX", "DXY": "DX-Y.NYB", "JPY": "JPY=X", "RAME": "HG=F"}
DAL = "1971-01-01"
PASSO = 25          # sedute: dal 23/12 al 29/1
PASSO_CALO = 63     # sedute per la prova C1
CALO = -0.10
GIORNI_RIALZO = 100
SOPRA_OBIETTIVO = 0.25
SCARTO_VOL = -4.0
CROLLO_VIX = -0.40
QUOTA_ATM = 0.87    # volatilità alla pari a 25 sedute come quota del VIX (24/12/2026: 12,8 contro 14,8)
SOGLIA_T = 2.4      # sei prove: 5% diviso sei, da un lato solo
MIN_EPISODI = 30
# prova → metà del divario misurato il 24/12/2026, in frazione
MEZZO_DIVARIO = {"A1": 0.115, "A2": 0.085, "A3": 0.03, "A4": 0.04}


# ---------------------------------------------------------------- scarico (solo Actions)

def _leggi_fred(testo: str) -> dict[str, float]:
    return {o["date"]: float(o["value"]) for o in json.loads(testo).get("observations", [])
            if o.get("value") not in (None, ".", "")}


def scarica(chiave: str) -> dict:
    import yfinance as yf  # solo nelle Actions

    from .backtest import cambio_yahoo
    serie, errori = {}, {}
    for s in SERIE_FRED:
        try:
            serie[s] = _leggi_fred(_http(FRED.format(s=s, k=chiave)))
        except RuntimeError as e:
            errori[s] = str(e)
    for nome, simbolo in SERIE_YAHOO.items():
        try:
            df = cambio_yahoo(simbolo, yf.Ticker(simbolo).history(period="max", interval="1d", auto_adjust=False))
            serie[nome] = {i.strftime("%Y-%m-%d"): round(float(v), 5) for i, v in df["Close"].dropna().items()
                           if i.strftime("%Y-%m-%d") >= DAL and v > 0}
        except Exception as e:  # noqa: BLE001
            errori[nome] = type(e).__name__
    return {"creato": datetime.now(timezone.utc).isoformat(timespec="seconds"), "serie": serie, "errori": errori}


# ---------------------------------------------------------------- stati

def _ultimo(date_: list[str], valori: dict[str, float], g: str) -> float | None:
    i = bisect_right(date_, g)
    return valori[date_[i - 1]] if i else None


def obiettivo(serie: dict) -> dict[str, float]:
    """Limite alto dell'obiettivo Fed: DFEDTAR fino al 15/12/2008, poi DFEDTARU."""
    alto = serie.get("DFEDTARU", {})
    inizio = min(alto) if alto else "9999"
    return {**{g: v for g, v in serie.get("DFEDTAR", {}).items() if g < inizio}, **alto}


def stato_a(serie: dict, giorni: list[str]) -> dict[str, bool]:
    ob = obiettivo(serie)
    g_ob = sorted(ob)
    mosse = [(b, ob[b] - ob[a]) for a, b in zip(g_ob, g_ob[1:]) if abs(ob[b] - ob[a]) > 1e-9]
    date_mosse = [m[0] for m in mosse]
    due, g_due = serie["DGS2"], sorted(serie["DGS2"])
    out = {}
    for g in giorni:
        i, limite, tasso = bisect_right(date_mosse, g), _ultimo(g_ob, ob, g), _ultimo(g_due, due, g)
        if not i or limite is None or tasso is None:
            continue
        data, passo = mosse[i - 1]
        recente = (date.fromisoformat(g) - date.fromisoformat(data)).days <= GIORNI_RIALZO
        out[g] = passo > 0 and recente and tasso - limite >= SOPRA_OBIETTIVO - 1e-9
    return out


def vol_vista(px: list[float], i: int, n: int = 21) -> float | None:
    """Volatilità annua in punti delle n sedute che finiscono in i (i incluso)."""
    if i < n or i >= len(px):
        return None
    r = [math.log(px[j] / px[j - 1]) for j in range(i - n + 1, i + 1)]
    return st.pstdev(r) * math.sqrt(252) * 100


# ---------------------------------------------------------------- episodi e confronti

def episodi(indici: list[int], passo: int) -> list[int]:
    out: list[int] = []
    for i in indici:
        if not out or i - out[-1] >= passo:
            out.append(i)
    return out


def _confronto(esiti: list[int], tutti: list[int]) -> dict:
    n, m = len(esiti), len(tutti)
    if not n or not m:
        return {"n": n, "n_tutte": m}
    f, f0 = sum(esiti) / n, sum(tutti) / m
    es = math.sqrt(f * (1 - f) / n + f0 * (1 - f0) / m)
    meta = n // 2
    a, b = (sum(esiti[:meta]) / meta if meta else None), sum(esiti[meta:]) / (n - meta)
    return {"n": n, "frequenza": round(f, 3), "n_tutte": m, "frequenza_tutte": round(f0, 3),
            "differenza": round(f - f0, 3), "t": round((f - f0) / es, 2) if es else None,
            "prima_meta": round(a, 3) if a is not None else None, "seconda_meta": round(b, 3)}


def _media(x: list[float]) -> dict:
    if len(x) < 2:
        return {"n": len(x)}
    m, s = st.mean(x), st.stdev(x)
    return {"n": len(x), "media": round(m, 4), "mediana": round(st.median(x), 4),
            "t": round(m / (s / math.sqrt(len(x))), 2) if s else None}


def prova_verso(px: dict[str, float], stato: dict[str, bool], su: bool, passo: int = PASSO) -> dict:
    """Frequenza con cui il prezzo dopo `passo` sedute è più alto (su) o più basso, nello stato e in tutte le date."""
    g = [d for d in sorted(px) if d in stato]
    v = [px[d] for d in g]
    ultimi = len(g) - passo
    rend = [v[i + passo] / v[i] - 1 for i in range(max(0, ultimi))]
    nostro = [int(r > 0) if su else int(r < 0) for r in rend]
    dentro = episodi([i for i in range(len(rend)) if stato[g[i]]], passo)
    fuori = list(range(0, len(rend), passo))
    return {**_confronto([nostro[i] for i in dentro], [nostro[i] for i in fuori]), "dal": g[0] if g else None,
            "rendimento_stato": _media([rend[i] for i in dentro]), "rendimento_tutte": _media([rend[i] for i in fuori]),
            "episodi": [g[i] for i in dentro]}


def premio_straddle(vol_punti: float, passo: int = PASSO) -> float:
    """Straddle alla pari sul termine, in frazione del prezzo (Black-Scholes, tassi zero)."""
    s = vol_punti / 100 * math.sqrt(passo / 252)
    return 2 * math.erf(s / 2 / math.sqrt(2))


def _peggiore(v: list[float], i: int, n: int) -> float:
    return min(v[i + 1:i + n + 1]) / v[i] - 1


def prove_volatilita(spx: dict[str, float], vix: dict[str, float]) -> dict:
    g = [d for d in sorted(spx) if d in vix]
    v, w = [spx[d] for d in g], [vix[d] for d in g]
    n = len(g)
    rv = [vol_vista(v, i) for i in range(n)]
    b = [i for i in range(21, n - 21) if w[i] - rv[i] <= SCARTO_VOL]
    supera = {i: int(rv[i + 21] > w[i]) for i in range(21, n - 21)}
    dentro, fuori = episodi(b, PASSO), list(range(21, n - 21, PASSO))
    guadagno = {i: abs(v[i + PASSO] / v[i] - 1) / premio_straddle(QUOTA_ATM * w[i]) - 1 for i in range(21, n - PASSO)}
    media200 = [sum(v[i - 199:i + 1]) / 200 if i >= 199 else None for i in range(n)]
    c = [i for i in range(199, n - PASSO_CALO) if w[i] / w[i - 21] - 1 <= CROLLO_VIX and v[i] > media200[i]]
    calo = {i: int(_peggiore(v, i, PASSO_CALO) <= CALO) for i in range(199, n - PASSO_CALO)}
    dc, fc = episodi(c, PASSO_CALO), list(range(199, n - PASSO_CALO, PASSO_CALO))
    return {
        "B1": {**_confronto([supera[i] for i in dentro], [supera[i] for i in fuori]), "dal": g[0] if g else None,
               "straddle_stato": _media([guadagno[i] for i in dentro if i in guadagno]),
               "straddle_tutte": _media([guadagno[i] for i in fuori if i in guadagno]),
               "episodi": [g[i] for i in dentro]},
        "C1": {**_confronto([calo[i] for i in dc], [calo[i] for i in fc]), "dal": g[0] if g else None,
               "rendimento_stato": _media([v[i + PASSO_CALO] / v[i] - 1 for i in dc]),
               "rendimento_tutte": _media([v[i + PASSO_CALO] / v[i] - 1 for i in fc]),
               "episodi": [g[i] for i in dc]},
    }


def promossa(r: dict, mezzo: float = 0.0) -> bool:
    if r.get("n", 0) < MIN_EPISODI or r.get("t") is None:
        return False
    base = r["frequenza_tutte"]
    return (r["differenza"] >= mezzo and r["t"] >= SOGLIA_T and r["prima_meta"] > base and r["seconda_meta"] > base)


def prova(dati: dict) -> dict:
    s = dati["serie"]
    stati = {k: stato_a(s, sorted(s[k])) for k in ("SPX", "DXY", "JPY", "RAME") if k in s}
    out = {"A1": prova_verso(s["SPX"], stati["SPX"], su=False), "A2": prova_verso(s["DXY"], stati["DXY"], su=True),
           "A3": prova_verso(s["JPY"], stati["JPY"], su=False), "A4": prova_verso(s["RAME"], stati["RAME"], su=False),
           **prove_volatilita(s["SPX"], s["VIX"])}
    for k, r in out.items():
        r["promossa"] = promossa(r, MEZZO_DIVARIO.get(k, 0.0))
    # solo descrittivo: cali del 10% in 63 sedute nello stato A
    g = [d for d in sorted(s["SPX"]) if d in stati["SPX"]]
    v = [s["SPX"][d] for d in g]
    fine = len(g) - PASSO_CALO
    calo = [int(_peggiore(v, i, PASSO_CALO) <= CALO) for i in range(max(0, fine))]
    dentro = episodi([i for i in range(len(calo)) if stati["SPX"][g[i]]], PASSO_CALO)
    descrittivo = _confronto([calo[i] for i in dentro], calo[::PASSO_CALO])
    # dove siamo oggi
    gv = [d for d in sorted(s["SPX"]) if d in s["VIX"]]
    vv, wv = [s["SPX"][d] for d in gv], [s["VIX"][d] for d in gv]
    k = len(gv) - 1
    oggi = {"data": gv[k], "stato_a": stati["SPX"].get(gv[k]), "vix": wv[k], "vol_vista_21": round(vol_vista(vv, k) or 0, 1),
            "vix_21_sedute": round(wv[k] / wv[k - 21] - 1, 3) if k >= 21 else None,
            "sopra_media_200": vv[k] > sum(vv[-200:]) / 200 if k >= 199 else None}
    return {"creato": dati["creato"], "oggi": oggi, "prove": out, "descrittivo_calo_in_stato_a": descrittivo}


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = sys.argv[1:] if argv is None else argv
    CARTELLA.mkdir(parents=True, exist_ok=True)
    f = CARTELLA / "serie.json"
    if argv and argv[0] == "scarica":
        dati = scarica(os.environ.get("FRED_API_KEY", "").strip())
        f.write_text(json.dumps(dati, separators=(",", ":")))
        print({k: len(v) for k, v in dati["serie"].items()}, dati["errori"])
        return 0
    esito = prova(json.loads(f.read_text()))
    (CARTELLA / "esito.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1))
    print(json.dumps({**esito, "prove": {k: {a: b for a, b in v.items() if a != "episodi"}
                                         for k, v in esito["prove"].items()}}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
