"""Momento sulle singole azioni dell'S&P 500 con l'elenco dei titoli di allora (23/12/2026).

Due famiglie, regole scritte prima in `analisi/claude/2026-12-23-momento-azioni-regole.md`:
- `momento`: ogni 21 sedute, tra i membri dell'S&P 500 *di quel giorno* con un prezzo, i `primi` con il rendimento
  migliore da t−252 a t−21; si tiene chi resta entro 2×`primi` (meno ordini); fuori tutto se SPY è sotto la media a
  200 sedute (con `filtro`).
- `difensivo`: come sopra, ma solo tra la metà meno volatile (deviazione dei rendimenti a 252 sedute).

L'elenco storico viene da github.com/fja05680/sp500 (`S&P 500 Ticker Intervals.csv`, membri per data, controllato
contro gli annunci S&P). I prezzi dei titoli usciti dalla borsa non ci sono gratis (Yahoo tiene solo i simboli vivi):
il resoconto misura la *copertura* (quota dei membri con un prezzo a ogni giro) e rifà la regola con l'elenco di oggi,
per vedere quanto pesa l'errore. Un simbolo riusato da un'altra società vale solo nell'ultimo intervallo.

Conto: `primi` posizioni da `posizione` ciascuna, commissione per ordine e scarto in punti base; tasse italiane al 26% sulle plusvalenze nette
dell'anno, con le minusvalenze riportate per 4 anni (azioni singole: redditi diversi). SPY tenuto paga il 26% alla fine.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

URL_INTERVALLI = "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Ticker%20Intervals.csv"
FILE = Path("dati/backtest/azioni_momento.json")
ALIQUOTA = 0.26
ANNI_RIPORTO = 4


def intervalli(df: pd.DataFrame) -> pd.DataFrame:
    """ticker, inizio, fine (esclusa; NaT = ancora membro), valido_dal: per un simbolo riusato da un'altra società i
    prezzi di Yahoo sono della società nuova, quindi gli intervalli più vecchi non hanno prezzo valido."""
    d = df.copy()
    d["inizio"] = pd.to_datetime(d["start_date"])
    d["fine"] = pd.to_datetime(d["end_date"])
    ultima = d.sort_values("inizio").groupby("ticker").tail(1).set_index("ticker")["company"]
    d["riusato"] = d["company"] != d["ticker"].map(ultima)
    return d[["ticker", "company", "inizio", "fine", "riusato"]].reset_index(drop=True)


def membri_al(iv: pd.DataFrame, giorno: pd.Timestamp, con_prezzo_valido: bool = True) -> list[str]:
    m = (iv["inizio"] <= giorno) & (iv["fine"].isna() | (iv["fine"] > giorno))
    if con_prezzo_valido:
        m &= ~iv["riusato"]
    return sorted(set(iv.loc[m, "ticker"]))


def simbolo_yahoo(t: str) -> str:
    return t.replace(".", "-")


@dataclass
class Parametri:
    primi: int = 15
    finestra: int = 252
    salto: int = 21
    ribilancio: int = 21
    filtro: bool = True
    difensivo: bool = False
    posizione: float = 1000.0     # capitale = primi × posizione
    commissione: float = 1.0      # per ordine, nella valuta dei prezzi
    scarto_bps: float = 5.0


    @property
    def capitale(self) -> float:
        return self.primi * self.posizione


@dataclass
class Esito:
    valore: pd.Series
    ordini: int = 0
    commissioni: float = 0.0
    tasse: float = 0.0
    copertura: list = field(default_factory=list)   # (data, membri, con prezzo)
    titoli_medi: float = 0.0
    finale_dopo_tasse: float = 0.0


def classifica(P: pd.DataFrame, i: int, candidati: list[str], p: Parametri) -> list[str]:
    """Candidati ordinati per momento (t−finestra → t−salto); con `difensivo` solo la metà meno volatile."""
    if i < p.finestra:
        return []
    a, b = P.iloc[i - p.finestra], P.iloc[i - p.salto]
    c = [x for x in candidati if x in P.columns and pd.notna(a.get(x)) and pd.notna(b.get(x)) and pd.notna(P.iloc[i][x])]
    if not c:
        return []
    mom = (b[c] / a[c] - 1).dropna()
    if p.difensivo and len(mom) > 1:
        vol = P[mom.index].iloc[i - p.finestra:i + 1].pct_change().std()
        mom = mom[vol <= vol.median()]
    return list(mom.sort_values(ascending=False).index)


def _tassa_anno(guadagno: float, riporti: list[tuple[int, float]], anno: int) -> tuple[float, list]:
    riporti = [(a, m) for a, m in riporti if anno - a <= ANNI_RIPORTO and m > 0]
    if guadagno < 0:
        return 0.0, riporti + [(anno, -guadagno)]
    base = guadagno
    nuovi = []
    for a, m in sorted(riporti):
        usa = min(m, base)
        base -= usa
        if m - usa > 0:
            nuovi.append((a, m - usa))
    return ALIQUOTA * base, nuovi


def simula(P: pd.DataFrame, iv: pd.DataFrame | None, spy: pd.Series, p: Parametri,
           elenco_fisso: list[str] | None = None) -> Esito:
    """Simulazione giornaliera su chiusure rettificate (P, colonne = ticker dell'elenco). `elenco_fisso` usa sempre
    lo stesso elenco (per misurare l'errore di sopravvivenza)."""
    P = P.sort_index()
    spy = spy.reindex(P.index).ffill()
    sma = spy.rolling(200, min_periods=200).mean()
    ultimo = P.ffill()
    cassa, quote, costo = p.capitale, {}, {}
    realizzato, riporti, anno_corrente = 0.0, [], P.index[0].year
    valori, esito = [], Esito(valore=pd.Series(dtype=float))
    tenuti = []

    def vendi(x, prezzo):
        nonlocal cassa, realizzato
        v = quote[x] * prezzo
        spesa = p.commissione + v * p.scarto_bps / 1e4
        cassa += v - spesa
        realizzato += v - spesa - costo[x]
        esito.ordini += 1
        esito.commissioni += spesa
        del quote[x], costo[x]

    for i, g in enumerate(P.index):
        if g.year != anno_corrente:  # tasse dell'anno chiuso
            t, riporti = _tassa_anno(realizzato, riporti, anno_corrente)
            cassa -= t
            esito.tasse += t
            realizzato, anno_corrente = 0.0, g.year
        px = ultimo.iloc[i]
        if i >= p.finestra and (i - p.finestra) % p.ribilancio == 0:
            membri = elenco_fisso if elenco_fisso is not None else membri_al(iv, g)
            con_prezzo = [x for x in membri if x in P.columns and pd.notna(P.iloc[i].get(x))]
            esito.copertura.append((g.date().isoformat(), len(membri), len(con_prezzo)))
            fuori = p.filtro and not (pd.notna(sma.iloc[i]) and spy.iloc[i] > sma.iloc[i])
            rango = [] if fuori else classifica(P, i, con_prezzo, p)
            posto = {x: k for k, x in enumerate(rango)}
            restano = [x for x in quote if x in posto and posto[x] < 2 * p.primi]
            for x in list(quote):
                if x not in restano:
                    vendi(x, px[x])
            nuovi = [x for x in rango if x not in restano][: max(0, p.primi - len(restano))]
            if nuovi:
                totale = cassa + sum(quote[x] * px[x] for x in quote)
                quota = min(totale / p.primi, cassa / len(nuovi))
                for x in nuovi:
                    spesa = p.commissione + quota * p.scarto_bps / 1e4
                    if quota - spesa <= 0:
                        continue
                    quote[x] = (quota - spesa) / px[x]
                    costo[x] = quota
                    cassa -= quota
                    esito.ordini += 1
                    esito.commissioni += spesa
        tenuti.append(len(quote))
        valori.append(cassa + sum(quote[x] * px[x] for x in quote))
    esito.valore = pd.Series(valori, index=P.index)
    esito.titoli_medi = float(np.mean(tenuti)) if tenuti else 0.0
    # fine: si vende tutto e si pagano le tasse sull'anno e sul riporto
    finale = esito.valore.iloc[-1]
    latente = sum(quote[x] * ultimo.iloc[-1][x] - costo[x] for x in quote)
    t, _ = _tassa_anno(realizzato + latente, riporti, anno_corrente)
    esito.tasse += t
    esito.finale_dopo_tasse = finale - t
    return esito


def misure(v: pd.Series, finale_dopo_tasse: float | None = None, capitale: float | None = None) -> dict:
    r = v.pct_change().dropna()
    anni = (v.index[-1] - v.index[0]).days / 365.25
    out = {"dal": v.index[0].date().isoformat(), "al": v.index[-1].date().isoformat(),
           "rendimento_annuo": round((v.iloc[-1] / v.iloc[0]) ** (1 / anni) - 1, 4) if anni > 0 else None,
           "sharpe": round(float(r.mean() / r.std() * math.sqrt(252)), 2) if r.std() > 0 else None,
           "max_drawdown": round(float((v / v.cummax() - 1).min()), 4)}
    if finale_dopo_tasse is not None and capitale and anni > 0:
        out["rendimento_annuo_dopo_tasse"] = round((finale_dopo_tasse / capitale) ** (1 / anni) - 1, 4)
    return out


def spy_tenuto(spy: pd.Series, capitale: float, commissione: float) -> dict:
    v = (spy / spy.iloc[0]) * (capitale - commissione)
    guadagno = v.iloc[-1] - capitale
    return misure(v, v.iloc[-1] - ALIQUOTA * max(0.0, guadagno), capitale)


def valuta(es: dict, spy: dict) -> dict:
    """Regola del 13/12 (Sharpe ≥ SPY − 0,10 e drawdown migliore) e domanda del 23/12 (batte SPY dopo tasse)."""
    regola = es["sharpe"] is not None and es["sharpe"] >= spy["sharpe"] - 0.10 and es["max_drawdown"] > spy["max_drawdown"]
    batte = es.get("rendimento_annuo_dopo_tasse", -9) > spy.get("rendimento_annuo_dopo_tasse", 9)
    return {"regola_13_12": bool(regola), "batte_spy_dopo_tasse": bool(batte), "promossa": bool(regola and batte)}


def _prezzi(tickers: list[str], dal: str) -> pd.DataFrame:  # pragma: no cover - rete
    import yfinance as yf

    pezzi = []
    for k in range(0, len(tickers), 150):
        blocco = tickers[k:k + 150]
        d = yf.download([simbolo_yahoo(t) for t in blocco], start=dal, auto_adjust=True, progress=False, threads=True)
        c = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d[["Close"]]
        c.columns = [str(x).replace("-", ".") for x in c.columns]
        pezzi.append(c)
    P = pd.concat(pezzi, axis=1)
    return P.loc[:, ~P.columns.duplicated()]


def main() -> int:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import io
    import urllib.request

    testo = urllib.request.urlopen(URL_INTERVALLI, timeout=60).read().decode("utf-8")
    iv = intervalli(pd.read_csv(io.StringIO(testo)))
    dal = "1999-01-01"
    iv = iv[(iv["fine"].isna()) | (iv["fine"] > pd.Timestamp("2000-01-01"))]
    P = _prezzi(sorted(set(iv["ticker"])), dal)
    spy = _prezzi(["SPY"], dal)["SPY"].dropna()
    P = P.reindex(spy.index)
    oggi = membri_al(iv, P.index[-1])
    out = {"generato": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M UTC"), "fonte_elenco": URL_INTERVALLI,
           "titoli_con_prezzo": int(P.notna().any().sum()), "titoli_nell_elenco": int(iv["ticker"].nunique()),
           "varianti": {}}
    base = Parametri()
    varianti = {"momento_15_filtro": base, "momento_10_filtro": Parametri(primi=10),
                "momento_15_senza_filtro": Parametri(filtro=False), "momento_10_senza_filtro": Parametri(primi=10, filtro=False),
                "difensivo_15_filtro": Parametri(difensivo=True), "difensivo_10_filtro": Parametri(primi=10, difensivo=True),
                "difensivo_15_senza_filtro": Parametri(difensivo=True, filtro=False),
                "difensivo_10_senza_filtro": Parametri(primi=10, difensivo=True, filtro=False)}
    for nome, p in varianti.items():
        for periodo in ("2001-01-01", "2010-01-01"):
            Pp, sp = P[P.index >= pd.Timestamp(periodo) - pd.Timedelta(days=400)], spy[spy.index >= pd.Timestamp(periodo) - pd.Timedelta(days=400)]
            e = simula(Pp, iv, sp, p)
            v = e.valore[e.valore.index >= periodo]
            v = v / v.iloc[0] * p.capitale
            m = misure(v, e.finale_dopo_tasse * p.capitale / e.valore[e.valore.index >= periodo].iloc[0], p.capitale)
            anni = (v.index[-1] - v.index[0]).days / 365.25
            cop = [c for c in e.copertura if c[0] >= periodo]
            s = spy_tenuto(sp[sp.index >= periodo], p.capitale, p.commissione + p.capitale * p.scarto_bps / 1e4)
            out["varianti"].setdefault(nome, {})[periodo[:4]] = {
                **m, "spy": s, **valuta(m, s), "ordini_anno": round(e.ordini / max(anni, 1e-9), 1),
                "commissioni_anno_pct": round(100 * e.commissioni / max(anni, 1e-9) / p.capitale, 2),
                "titoli_medi": round(e.titoli_medi, 1),
                "copertura_media": round(float(np.mean([c[2] / c[1] for c in cop])), 3) if cop else None,
                "copertura_minima": round(float(min(c[2] / c[1] for c in cop)), 3) if cop else None}
        if nome.endswith("15_filtro"):  # stesso giro con l'elenco di oggi: quanto gonfia la sopravvivenza
            e2 = simula(P[P.index >= "1999-06-01"], None, spy[spy.index >= "1999-06-01"], p, elenco_fisso=oggi)
            v2 = e2.valore[e2.valore.index >= "2001-01-01"]
            out["varianti"][nome]["elenco_di_oggi_2001"] = misure(v2 / v2.iloc[0] * p.capitale)
    FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:6000])
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
