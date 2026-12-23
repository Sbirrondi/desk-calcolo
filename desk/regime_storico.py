"""Regime macro con dati «di allora» e prova sui rendimenti successivi (23/12/2026).

Regole scritte prima della prova in `analisi/claude/2026-12-23-regime-macro-regole-prima.md`: non cambiarle qui
senza scriverlo come prova nuova. Quattro pilastri (crescita, inflazione, credito, liquidità) letti a fine mese con
la sola prima uscita di ogni dato (ALFRED `output_type=4`) o con serie di mercato non rivedute; punteggio 0-4;
rendimento in eccesso dell'S&P 500 a 3, 6, 12 mesi; errori Newey-West; regola «S&P se ≤ 1, T-bill se ≥ 2».

`scarica` gira solo dalle Actions del repo pubblico (serve FRED_API_KEY nei segreti; la chiave non finisce mai in
un file, in un log o in un messaggio d'errore). `prova` non usa la rete.
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

CARTELLA = Path("dati/regime_storico")
PRIMA_USCITA = ("INDPRO", "UNRATE", "CPIAUCSL")  # rivedute: serve la prima uscita
MERCATO = ("BAA", "GS10", "TB3MS", "FEDFUNDS")  # non rivedute
ORIZZONTI = (3, 6, 12)
RITARDO_RISERVA = 2  # mesi, dove ALFRED non ha la prima uscita
MAX_GIORNI_USCITA = 120  # oltre, la «prima uscita» è il primo archivio ALFRED, non l'uscita vera
COSTO_CAMBIO = 0.001
ALFRED = ("https://api.stlouisfed.org/fred/series/observations?series_id={s}&file_type=json&api_key={k}"
          "&realtime_start=1776-07-04&realtime_end=9999-12-31&output_type=4")
FRED = "https://api.stlouisfed.org/fred/series/observations?series_id={s}&file_type=json&api_key={k}"
YAHOO = ("https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1mo&period1=-1325635200"
         "&period2={fine}&events=history")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


# ---------------------------------------------------------------- scarico (solo Actions)

def _http(url: str, chiave: str = "") -> str:
    """GET; negli errori l'indirizzo non compare mai (contiene la chiave)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(type(e).__name__) from None


def _mese(testo: str) -> str:
    return testo[:7]


def leggi_fred(testo: str, con_uscita: bool) -> list[dict]:
    out = []
    for o in json.loads(testo).get("observations", []):
        if o.get("value") in (None, ".", ""):
            continue
        r = {"mese": _mese(o["date"]), "valore": float(o["value"])}
        if con_uscita:
            r["uscita"] = o["realtime_start"]
        out.append(r)
    return out


def leggi_yahoo(testo: str) -> dict[str, float]:
    r = json.loads(testo)["chart"]["result"][0]
    out = {}
    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]):
        if c is not None:
            out[datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m")] = float(c)
    return out


def _yfinance() -> dict[str, float]:
    import yfinance as yf  # solo nelle Actions
    df = yf.Ticker("^GSPC").history(period="max", interval="1d", auto_adjust=False)  # il mensile parte dal 1985
    out: dict[str, float] = {}
    for i, v in df["Close"].dropna().items():
        out[i.strftime("%Y-%m")] = float(v)  # resta l'ultima chiusura del mese
    return out


def scarica(chiave: str, http: Callable[[str], str] = _http, yfinance: Callable | None = _yfinance) -> dict:
    serie, errori = {}, {}
    for s in PRIMA_USCITA:
        try:
            serie[s + "_prima"] = leggi_fred(http(ALFRED.format(s=s, k=chiave)), True)
            serie[s] = leggi_fred(http(FRED.format(s=s, k=chiave)), False)
        except RuntimeError as e:
            errori[s] = str(e)
    for s in MERCATO:
        try:
            serie[s] = leggi_fred(http(FRED.format(s=s, k=chiave)), False)
        except RuntimeError as e:
            errori[s] = str(e)
    if yfinance:  # prima il giornaliero di yfinance: il mensile di Yahoo parte solo dal 1985
        try:
            serie["GSPC"] = yfinance()
        except Exception as e:  # noqa: BLE001
            errori["GSPC_yfinance"] = type(e).__name__
    fine = int(datetime.now(timezone.utc).timestamp())
    for host in ("query1", "query2"):
        if "GSPC" in serie:
            break
        try:
            serie["GSPC"] = leggi_yahoo(http(YAHOO.format(fine=fine).replace("query1", host)))
        except (RuntimeError, KeyError, IndexError, TypeError) as e:
            errori["GSPC"] = str(e) or type(e).__name__
    if "GSPC" in serie:
        errori.pop("GSPC", None)
    return {"creato": datetime.now(timezone.utc).isoformat(timespec="seconds"), "serie": serie, "errori": errori}


# ---------------------------------------------------------------- calcolo (nessuna rete)

def _mesi(da: str, a: str) -> list[str]:
    y, m = map(int, da.split("-"))
    ya, ma = map(int, a.split("-"))
    out = []
    while (y, m) <= (ya, ma):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _sposta(mese: str, n: int) -> str:
    y, m = map(int, mese.split("-"))
    k = y * 12 + (m - 1) + n
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def _fine_mese(mese: str) -> date:
    y, m = map(int, mese.split("-"))
    return date(y + (m == 12), m % 12 + 1, 1)  # primo del mese dopo: l'uscita deve essere prima


def noto_a(prima: list[dict], attuale: list[dict], mese_t: str) -> dict[str, float]:
    """Valori di un dato riveduto noti alla fine di `mese_t`: prima uscita se è un'uscita vera (entro
    MAX_GIORNI_USCITA dal mese di riferimento) e uscita prima della fine di t; per i mesi senza prima uscita vera,
    valore attuale con RITARDO_RISERVA mesi."""
    limite = _fine_mese(mese_t)
    vere = {}
    for r in prima:
        usc = date.fromisoformat(r["uscita"])
        if (usc - date.fromisoformat(r["mese"] + "-01")).days <= MAX_GIORNI_USCITA + 31:
            vere[r["mese"]] = (usc, r["valore"])
    out = {}
    ultimo_riserva = _sposta(mese_t, -RITARDO_RISERVA)
    for r in attuale:
        m = r["mese"]
        if m in vere:
            if vere[m][0] < limite:
                out[m] = vere[m][1]
        elif m <= ultimo_riserva:
            out[m] = r["valore"]
    return out


def _mappa(righe: list[dict]) -> dict[str, float]:
    return {r["mese"]: r["valore"] for r in righe}


def _v(d: dict[str, float], m: str) -> float:
    """Valore del mese o, se manca (es. ottobre 2025, dati non raccolti per lo stop del governo USA), quello del
    mese prima più vicino entro 3 mesi."""
    for i in range(4):
        k = _sposta(m, -i)
        if k in d:
            return d[k]
    raise KeyError(m)


def pilastri(serie: dict, mese_t: str) -> dict | None:
    """Stato dei quattro pilastri a fine `mese_t` (True = allarme), o None se manca un dato."""
    ip = noto_a(serie["INDPRO_prima"], serie["INDPRO"], mese_t)
    un = noto_a(serie["UNRATE_prima"], serie["UNRATE"], mese_t)
    cpi = noto_a(serie["CPIAUCSL_prima"], serie["CPIAUCSL"], mese_t)
    baa, g10, tb, ff = (_mappa(serie[k]) for k in ("BAA", "GS10", "TB3MS", "FEDFUNDS"))
    try:
        u_ip = max(ip)
        ip_aa = ip[u_ip] / _v(ip, _sposta(u_ip, -12)) - 1
        u_un = max(un)
        media3 = st.mean(_v(un, _sposta(u_un, -i)) for i in range(3))
        minimo12 = min(_v(un, _sposta(u_un, -i)) for i in range(3, 15))
        crescita = ip_aa < 0 or media3 - minimo12 >= 0.5
        u_c = max(cpi)
        aa = lambda m: _v(cpi, m) / _v(cpi, _sposta(m, -12)) - 1  # noqa: E731
        cpi_aa = aa(u_c)
        inflazione = cpi_aa > 0.04 and cpi_aa > aa(_sposta(u_c, -6))
        spr = lambda m: _v(baa, m) - _v(g10, m)  # noqa: E731
        storia = [spr(_sposta(mese_t, -i)) for i in range(1, 61)]
        credito = spr(mese_t) > st.median(storia) and spr(mese_t) - spr(_sposta(mese_t, -6)) > 0.5
        liquidita = _v(g10, mese_t) - _v(tb, mese_t) < 0 or _v(ff, mese_t) - cpi_aa * 100 > 3
    except (KeyError, ValueError, ZeroDivisionError):
        return None
    return {"crescita": crescita, "inflazione": inflazione, "credito": credito, "liquidita": liquidita,
            "punteggio": sum((crescita, inflazione, credito, liquidita))}


def classe(p: int) -> str:
    return "calmo" if p == 0 else "attenzione" if p == 1 else "allarme"


def newey_west(y: list[float], x: list[float], lag: int) -> tuple[float, float]:
    """OLS y = a + b·x; ritorna (b, t di b) con errori Newey-West (kernel di Bartlett)."""
    n = len(y)
    mx, my = st.mean(x), st.mean(y)
    sxx = sum((xi - mx) ** 2 for xi in x)
    b = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / sxx
    a = my - b * mx
    u = [(xi - mx) * (yi - a - b * xi) for xi, yi in zip(x, y)]
    s = sum(v * v for v in u)
    for j in range(1, lag + 1):
        w = 1 - j / (lag + 1)
        s += 2 * w * sum(u[i] * u[i - j] for i in range(j, n))
    se = math.sqrt(s) / sxx
    return b, (b / se if se else 0.0)


def _rend_eccesso(px: dict, tb: dict, m: str, h: int) -> float | None:
    fine = _sposta(m, h)
    if m not in px or fine not in px:
        return None
    try:
        bill = math.prod(1 + tb[_sposta(m, i)] / 1200 for i in range(1, h + 1)) - 1
    except KeyError:
        return None
    return (px[fine] / px[m] - 1) - bill


def _confronto(righe: list[dict], h: int) -> dict:
    sel = [r for r in righe if r[f"r{h}"] is not None and r["classe"] in ("calmo", "allarme")]
    y = [r[f"r{h}"] * 12 / h for r in sel]  # annualizzato semplice
    x = [1.0 if r["classe"] == "allarme" else 0.0 for r in sel]
    if len(set(x)) < 2:
        return {"n": len(sel)}
    b, t = newey_west(y, x, h)
    medie = {c: st.mean(r[f"r{h}"] * 12 / h for r in righe if r[f"r{h}"] is not None and r["classe"] == c)
             for c in ("calmo", "attenzione", "allarme")
             if any(r["classe"] == c and r[f"r{h}"] is not None for r in righe)}
    return {"n": len(sel), "differenza_annua": round(b, 4), "t_nw": round(t, 2),
            "media_annua": {k: round(v, 4) for k, v in medie.items()}}


def _regola(righe: list[dict], px: dict, tb: dict) -> dict:
    """S&P se il punteggio del mese prima è ≤ 1, T-bill se ≥ 2; costo a ogni cambio."""
    strat, bh, pos_prec = [], [], None
    for r in righe:
        m, dopo = r["mese"], _sposta(r["mese"], 1)
        if m not in px or dopo not in px or dopo not in tb:
            continue
        rs = px[dopo] / px[m] - 1
        rb = tb[dopo] / 1200
        dentro = r["punteggio"] <= 1
        v = rs if dentro else rb
        if pos_prec is not None and dentro != pos_prec:
            v -= COSTO_CAMBIO
        pos_prec = dentro
        strat.append((v, rb))
        bh.append((rs, rb))

    def misura(serie):
        ecc = [v - b for v, b in serie]
        sh = st.mean(ecc) / st.stdev(ecc) * math.sqrt(12)
        liv, picco, dd = 1.0, 1.0, 0.0
        for v, _ in serie:
            liv *= 1 + v
            picco = max(picco, liv)
            dd = min(dd, liv / picco - 1)
        anni = len(serie) / 12
        return {"sharpe": round(sh, 2), "drawdown": round(dd, 3), "cagr": round(liv ** (1 / anni) - 1, 4)}

    if len(strat) < 24:
        return {}
    s, b = misura(strat), misura(bh)
    fuori = sum(1 for r in righe if r["punteggio"] >= 2) / len(righe)
    return {"regola": s, "compra_e_tieni": b, "mesi": len(strat), "quota_fuori": round(fuori, 3)}


def prova(dati: dict, oggi: str | None = None) -> dict:
    serie = dati["serie"]
    mancano = [k for k in ("GSPC", "TB3MS", "BAA", "GS10", "FEDFUNDS", *PRIMA_USCITA) if k not in serie]
    if mancano:
        return {"errore": "mancano " + ", ".join(mancano)}
    px, tb = serie["GSPC"], _mappa(serie["TB3MS"])
    oggi = oggi or max(px)
    righe = []
    for m in _mesi("1950-01", oggi):
        p = pilastri(serie, m)
        if p is None:
            continue
        r = {"mese": m, **p, "classe": classe(p["punteggio"])}
        for h in ORIZZONTI:
            r[f"r{h}"] = _rend_eccesso(px, tb, m, h)
        righe.append(r)
    if not righe:
        return {"errore": "nessun mese con tutti i pilastri"}
    meta = "1990-01"
    esito = {"dal": righe[0]["mese"], "al": righe[-1]["mese"], "mesi": len(righe),
             "quota_classi": {c: round(sum(r["classe"] == c for r in righe) / len(righe), 3)
                              for c in ("calmo", "attenzione", "allarme")},
             "tutto": {h: _confronto(righe, h) for h in ORIZZONTI},
             "prima_del_1990": {h: _confronto([r for r in righe if r["mese"] < meta], h) for h in ORIZZONTI},
             "dal_1990": {h: _confronto([r for r in righe if r["mese"] >= meta], h) for h in ORIZZONTI},
             "regola": _regola(righe, px, tb),
             "oggi": {k: righe[-1][k] for k in ("mese", "crescita", "inflazione", "credito", "liquidita",
                                                "punteggio", "classe")}}
    esito["verdetto"] = verdetto(esito)
    esito["righe"] = [{k: r[k] for k in ("mese", "punteggio")} for r in righe]
    return esito


def verdetto(e: dict) -> dict:
    """I tre criteri scritti prima. Passa solo se tutti e tre tengono."""
    t12 = e["tutto"].get(12, {})
    c1 = t12.get("differenza_annua", 0) <= -0.04 and t12.get("t_nw", 0) <= -2
    c2 = all(e[k].get(12, {}).get("differenza_annua", 0) < 0 for k in ("prima_del_1990", "dal_1990"))
    rg = e.get("regola") or {}
    c3 = bool(rg) and (rg["regola"]["sharpe"] - rg["compra_e_tieni"]["sharpe"] >= 0.10
                       and rg["regola"]["drawdown"] >= rg["compra_e_tieni"]["drawdown"])
    return {"differenza_12_mesi": c1, "due_meta": c2, "regola_batte": c3, "passa": c1 and c2 and c3,
            "lettura": "predittivo" if (c1 and c2 and c3) else "solo descrittivo"}


def in_markdown(e: dict) -> str:
    if "errore" in e:
        return f"# Regime macro storico\n\nErrore: {e['errore']}\n"
    pct = lambda v: f"{v * 100:+.1f}%"  # noqa: E731
    v = e["verdetto"]
    o = e["oggi"]
    out = [f"# Regime macro con dati di allora ({e['dal']} - {e['al']}, {e['mesi']} mesi)", "",
           f"Verdetto: **{v['lettura']}** (differenza a 12 mesi {v['differenza_12_mesi']}, due metà {v['due_meta']}, "
           f"regola {v['regola_batte']}). Regole: analisi/claude/2026-12-23-regime-macro-regole-prima.md.", "",
           f"Oggi ({o['mese']}): punteggio {o['punteggio']} ({o['classe']}); crescita {o['crescita']}, inflazione "
           f"{o['inflazione']}, credito {o['credito']}, liquidità {o['liquidita']}.", "",
           "| Periodo | Orizzonte | Calmo | Attenzione | Allarme | Allarme − calmo | t NW |", "|---|---|---|---|---|---|---|"]
    for nome, k in (("Tutto", "tutto"), ("Prima del 1990", "prima_del_1990"), ("Dal 1990", "dal_1990")):
        for h in ORIZZONTI:
            c = e[k].get(h, {})
            m = c.get("media_annua", {})
            out.append(f"| {nome} | {h} mesi | {pct(m['calmo']) if 'calmo' in m else '—'} | "
                       f"{pct(m['attenzione']) if 'attenzione' in m else '—'} | "
                       f"{pct(m['allarme']) if 'allarme' in m else '—'} | "
                       f"{pct(c['differenza_annua']) if 'differenza_annua' in c else '—'} | {c.get('t_nw', '—')} |")
    rg = e.get("regola") or {}
    if rg:
        out += ["", f"Regola (S&P se punteggio ≤ 1): Sharpe {rg['regola']['sharpe']} contro {rg['compra_e_tieni']['sharpe']}, "
                    f"drawdown {pct(rg['regola']['drawdown'])} contro {pct(rg['compra_e_tieni']['drawdown'])}, "
                    f"fuori dal mercato {rg['quota_fuori'] * 100:.0f}% dei mesi. S&P senza dividendi (favorisce la regola)."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = sys.argv[1:] if argv is None else argv
    CARTELLA.mkdir(parents=True, exist_ok=True)
    if argv and argv[0] == "scarica":
        chiave = os.environ.get("FRED_API_KEY", "").strip()
        if not chiave:
            print("FRED_API_KEY mancante")
            return 1
        d = scarica(chiave)
        (CARTELLA / "serie.json").write_text(json.dumps(d, ensure_ascii=False))
        print("serie:", {k: len(v) for k, v in d["serie"].items()}, "errori:", d["errori"])
        return 0
    d = json.loads((CARTELLA / "serie.json").read_text())
    e = prova(d)
    (CARTELLA / "esito.json").write_text(json.dumps(e, ensure_ascii=False, indent=1))
    (CARTELLA / "ultimo.md").write_text(in_markdown(e))
    print(in_markdown(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
