"""Tre ipotesi su eventi numerosi dell'S&P 500: ingresso nell'indice, corsa prima dello stacco, corsa prima dei conti.

Regole scritte prima in `analisi/claude/2026-12-23-tre-eventi-regole.md` (repo privato). Prezzi Yahoo rettificati ed
elenco storico fja05680; ogni operazione da 1.000 € paga 2 × (1/1.000 + 0,05%); l'eccesso è contro SPY lordo negli
stessi giorni; t per mese, soglia 3; dopo le tasse (26% sul rendimento medio, le plusvalenze su azioni si compensano)
deve battere SPY. Gira nelle Actions pubbliche (controllo.yml, modo `tre_eventi`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from desk.azioni_momento import URL_INTERVALLI, intervalli, simbolo_yahoo

FILE = Path("dati/backtest/tre_eventi.json")
COSTO = 2 * (1.0 / 1000.0 + 0.0005)
ALIQUOTA = 0.26
MIN_EVENTI = 50
T_MIN = 3.0
DAL = "2001-01-01"
# (sedute dall'evento all'entrata, sedute dall'evento all'uscita)
FINESTRE = {"ingresso_sp500": (0, 20), "prima_dello_stacco": (-10, -1), "prima_dei_conti": (-6, -1),
            "caduta_senza_conti": (0, 5), "rottura_massimo_anno": (0, 20)}
CADUTA, CADUTA_SPY, DISTANZA_CADUTE, MARGINE_CONTI = 0.08, 0.02, 20, 2
BASE, DISTANZA_ROTTURE = 63, 63


def appartenenza(iv: pd.DataFrame) -> dict[str, list[tuple]]:
    out: dict[str, list[tuple]] = {}
    for _, r in iv[~iv["riusato"]].iterrows():
        out.setdefault(r["ticker"], []).append((r["inizio"], r["fine"]))
    return out


def membro(app: dict, ticker: str, giorno: pd.Timestamp) -> bool:
    return any(a <= giorno and (pd.isna(b) or b > giorno) for a, b in app.get(ticker, ()))


def ingressi(iv: pd.DataFrame) -> list[tuple[str, pd.Timestamp]]:
    """Primo giorno da membro; tolti simboli riusati e cambi di simbolo (stessa società con altro simbolo a ±5 giorni)."""
    out = []
    for _, r in iv[~iv["riusato"] & (iv["inizio"] >= pd.Timestamp(DAL))].iterrows():
        altri = iv[(iv["company"] == r["company"]) & (iv["ticker"] != r["ticker"]) & iv["fine"].notna()]
        if ((altri["fine"] - r["inizio"]).abs() <= pd.Timedelta(days=5)).any():
            continue
        out.append((r["ticker"], r["inizio"]))
    return out


def _distanziati(giorni: np.ndarray, distanza: int) -> list[int]:
    out, ultimo = [], -10 ** 9
    for k in giorni:
        if k - ultimo >= distanza:
            out.append(int(k))
            ultimo = k
    return out


def cadute(P: pd.DataFrame, conti: dict[str, list[pd.Timestamp]]) -> list[tuple[str, pd.Timestamp]]:
    """H8: chiusura almeno 8% sotto la precedente, SPY sopra −2%, nessun conto tra −2 e +2 sedute (conti per simbolo
    Yahoo; un titolo senza date dei conti resta fuori), un evento ogni 20 sedute."""
    r = P.pct_change(fill_method=None)
    date = P.index
    rs = r["SPY"].values
    out = []
    for y in P.columns:
        if y == "SPY" or y not in conti:
            continue
        pos_conti = np.array(sorted(set(int(date.searchsorted(g)) for g in conti[y])))
        k = np.flatnonzero((r[y].values <= -CADUTA) & (rs > -CADUTA_SPY))
        if pos_conti.size:
            vicino = np.abs(k[:, None] - pos_conti[None, :]).min(axis=1) <= MARGINE_CONTI if k.size else k.astype(bool)
            k = k[~vicino]
        out += [(y, date[i]) for i in _distanziati(k, DISTANZA_CADUTE)]
    return out


def rotture(P: pd.DataFrame) -> list[tuple[str, pd.Timestamp]]:
    """H9: chiusura sopra il massimo delle 252 sedute prima, massimo vecchio di almeno 63 sedute; uno ogni 63 sedute."""
    date = P.index
    out = []
    for y in P.columns:
        if y == "SPY":
            continue
        c = P[y]
        mx = c.shift(1).rolling(252, min_periods=252).max()
        recente = c.shift(1).rolling(BASE, min_periods=BASE).max()   # massimo vecchio = più alto del recente
        k = np.flatnonzero(((c > mx) & (mx > recente)).values)
        out += [(y, date[i]) for i in _distanziati(k, DISTANZA_ROTTURE)]
    return out


def operazioni(P: pd.DataFrame, eventi: list[tuple[str, pd.Timestamp]], finestra: tuple[int, int],
               app: dict | None = None) -> list[dict]:
    """eventi: (ticker, giorno). Seduta dell'evento = prima seduta >= giorno. Con `app`, solo membri in quel giorno."""
    date = P.index
    spy = P["SPY"].values
    pos = {c: i for i, c in enumerate(P.columns)}
    a_off, b_off = finestra
    out = []
    for t, g in eventi:
        y = simbolo_yahoo(t)
        if y not in pos or y == "SPY":
            continue
        k = int(date.searchsorted(g))
        a, b = k + a_off, k + b_off
        if a < 0 or b >= len(date) or k >= len(date) or (date[k] - g).days > 5:
            continue
        if app is not None and not membro(app, t, date[k]):
            continue
        c = P.iloc[:, pos[y]].values
        if not (c[a] > 0 and c[b] > 0 and spy[a] > 0 and spy[b] > 0):
            continue
        r, rs = float(c[b] / c[a] - 1), float(spy[b] / spy[a] - 1)
        out.append({"ticker": y, "evento": str(date[k].date()), "rendimento": r - COSTO, "spy": rs,
                    "eccesso": r - COSTO - rs})
    return out


def sintesi(righe: list[dict]) -> dict:
    if len(righe) < 3:
        return {"eventi": len(righe), "verdetto": "eventi insufficienti"}
    d = pd.DataFrame(righe)
    mesi = d["evento"].str[:7]
    g = d.groupby(mesi)["eccesso"].mean()
    t = float(g.mean() / (g.std(ddof=1) / math.sqrt(len(g)))) if len(g) > 2 and g.std(ddof=1) > 0 else float("nan")
    m = float(d["rendimento"].mean())
    dopo_tasse = m * (1 - ALIQUOTA) if m > 0 else m
    spy = float(d["spy"].mean())
    ecc = float(d["eccesso"].mean())
    if len(d) < MIN_EVENTI:
        verdetto = "eventi insufficienti"
    elif ecc > 0 and t >= T_MIN and dopo_tasse > spy:
        verdetto = "passa"
    else:
        verdetto = "bocciata"
    return {"eventi": int(len(d)), "mesi": int(len(g)), "titoli": int(d["ticker"].nunique()),
            "eccesso_medio": round(ecc, 5), "eccesso_mediano": round(float(d["eccesso"].median()), 5),
            "t_per_mese": round(t, 2) if not math.isnan(t) else None,
            "quota_positivi": round(float((d["eccesso"] > 0).mean()), 3),
            "rendimento_medio_netto_costi": round(m, 5), "dopo_tasse": round(dopo_tasse, 5),
            "spy_medio": round(spy, 5), "verdetto": verdetto}


def per_periodo(righe: list[dict]) -> dict:
    return {"tutto": sintesi(righe), "2001_2009": sintesi([r for r in righe if r["evento"] < "2010"]),
            "dal_2010": sintesi([r for r in righe if r["evento"] >= "2010"])}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import time
    import urllib.request

    import yfinance as yf
    testo = urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8")
    iv = intervalli(pd.read_csv(io.StringIO(testo)))
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp(DAL))]
    app = appartenenza(iv)
    tick = sorted(set(iv.loc[~iv["riusato"], "ticker"]))
    chiusure, divid = [], []
    for k in range(0, len(tick) + 1, 150):
        blocco = [simbolo_yahoo(t) for t in tick[k:k + 150]] + (["SPY"] if k == 0 else [])
        if not blocco:
            continue
        d = yf.download(blocco, start="2000-06-01", auto_adjust=True, actions=True, progress=False, threads=True)
        chiusure.append(d["Close"])
        if "Dividends" in d.columns.get_level_values(0):
            divid.append(d["Dividends"])
    P = pd.concat(chiusure, axis=1)
    P = P.loc[:, ~P.columns.duplicated()]
    P = P[P["SPY"].notna()]
    P.index = pd.DatetimeIndex(P.index).tz_localize(None)
    D = pd.concat(divid, axis=1) if divid else pd.DataFrame()
    D = D.loc[:, ~D.columns.duplicated()]
    D.index = pd.DatetimeIndex(D.index).tz_localize(None)
    nomi = {simbolo_yahoo(t): t for t in tick}

    ev_ingresso = ingressi(iv)
    ev_stacco = [(nomi.get(c, c), g) for c in D.columns for g in D.index[(D[c] > 0).values] if g >= pd.Timestamp(DAL)]
    ev_conti, con_date, conti_y = [], 0, {}
    for t in tick:
        y = simbolo_yahoo(t)
        if y not in P.columns:
            continue
        try:
            e = yf.Ticker(y).get_earnings_dates(limit=100)
        except Exception:
            e = None
        if e is not None and len(e):
            con_date += 1
            conti_y[y] = list(pd.DatetimeIndex(e.index).tz_localize(None).normalize())
            for g in conti_y[y]:
                if pd.Timestamp(DAL) <= g < P.index[-1]:
                    ev_conti.append((t, g))
        time.sleep(0.3)
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"),
           "titoli_nell_elenco": len(tick), "titoli_con_prezzo": int(P.notna().any().sum()) - 1,
           "titoli_con_date_dei_conti": con_date, "ipotesi": {}}
    PP = P[P.index >= pd.Timestamp("2000-01-01")]
    ev_cadute = [(nomi.get(y, y), g) for y, g in cadute(PP, conti_y) if g >= pd.Timestamp(DAL)]
    ev_rotture = [(nomi.get(y, y), g) for y, g in rotture(PP) if g >= pd.Timestamp(DAL)]
    for nome, ev, usa_app in (("ingresso_sp500", ev_ingresso, False), ("prima_dello_stacco", ev_stacco, True),
                              ("prima_dei_conti", ev_conti, True), ("caduta_senza_conti", ev_cadute, True),
                              ("rottura_massimo_anno", ev_rotture, True)):
        righe = operazioni(P, ev, FINESTRE[nome], app if usa_app else None)
        out["ipotesi"][nome] = {"eventi_trovati": len(ev), **per_periodo(righe)}
        if nome == "prima_dei_conti" and con_date < len(tick) / 2:
            out["ipotesi"][nome]["verdetto"] = "non misurabile: date dei conti per meno di metà dei titoli"
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":  # pragma: no cover
    main()
