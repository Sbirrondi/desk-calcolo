"""Leva moderata sull'S&P 500 (2x solo in tendenza o a volatilità bassa) e vendita di put sull'indice (CBOE PUT).

Regole scritte prima in `analisi/claude/2026-12-23-leva-e-put-regole.md` (repo privato). Confronti: SPY tenuto e SPY a
pari rischio (scalato alla stessa volatilità, la parte sopra 1 finanziata come la leva). Tutto in dollari; il drawdown
in euro usa il cambio BCE ed è espresso per 10.000 € iniziali. Gira nelle Actions pubbliche (controllo.yml, modo
`leva`); i test usano dati finti."""
from __future__ import annotations

import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ALIQUOTA = 0.26
ANNI_RIPORTO = 4
FILE = Path("dati/backtest/leva_put.json")
SATELLITE = Path("dati/backtest/satellite_giornaliero.csv")
BCE = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata"
ORDINE_USD = 2.4        # 2,19 € a ordine su Xetra a scaglioni
SCARTO = 0.0010         # 10 punti base sulla somma girata
SPREAD_FIN = 0.0030     # finanziamento della leva sopra il tasso a 3 mesi
TER_2X = 0.0060
COSTO_PUT = 0.0050 + 0.0080   # liquidità IBKR sotto i T-bill + scarti e commissioni XSP
BASE_EUR = 10_000.0


def rendimento_leva(r: pd.Series, tasso: pd.Series, leva: float = 2.0, spread: float = SPREAD_FIN,
                    ter: float = TER_2X) -> pd.Series:
    """Rendimento giornaliero di un ETF a leva che si ribilancia ogni giorno. `tasso` è annuo in frazione."""
    t = tasso.reindex(r.index).ffill().fillna(0.0)
    return leva * r - (leva - 1) * (t + spread) / 252 - ter / 252


def tendenza(prezzo: pd.Series, finestra: int = 200, banda: float = 0.01) -> pd.Series:
    """Vero sopra la media × (1+banda), falso sotto media × (1−banda), in mezzo resta com'era."""
    m = prezzo.rolling(finestra).mean()
    stato, prec = [], False
    for p, mm in zip(prezzo.to_numpy(), m.to_numpy()):
        if np.isnan(mm):
            prec = False
        elif p > mm * (1 + banda):
            prec = True
        elif p < mm * (1 - banda):
            prec = False
        stato.append(prec)
    return pd.Series(stato, index=prezzo.index)


def vol_bassa(r: pd.Series, soglia: float = 0.15, finestra: int = 20) -> pd.Series:
    return (r.rolling(finestra).std() * np.sqrt(252) < soglia).fillna(False)


@dataclass
class Esito:
    valore: pd.Series
    ordini: int = 0
    tasse: float = 0.0
    finale_dopo_tasse: float = 0.0
    cambi: list = field(default_factory=list)


def simula_leva(r1: pd.Series, r2: pd.Series, acceso: pd.Series, spento: str = "uno",
                capitale: float = 10_000.0, ordine: float = ORDINE_USD, scarto: float = SCARTO) -> Esito:
    """Segnale alla chiusura di t, cambio alla chiusura di t+1: il rendimento del giorno d usa lo stato di d−2.
    Ogni cambio vende tutto (tassa del 26% sul guadagno, perdite non compensate) e compra l'altro strumento."""
    stato = acceso.reindex(r1.index).fillna(False).shift(2, fill_value=False).astype(bool)
    v, base, prec, ordini, tasse = capitale, capitale, None, 0, 0.0
    valori = []
    for d in r1.index:
        s = "due" if stato[d] else spento
        if prec is not None and s != prec:
            guad = v - base
            t = ALIQUOTA * guad if guad > 0 and prec != "liquidita" else 0.0
            n = (prec != "liquidita") + (s != "liquidita")
            v -= t + n * ordine + v * scarto * n
            tasse += t
            ordini += n
            base = v
        r = {"due": r2[d], "uno": r1[d], "liquidita": 0.0}[s]
        v *= 1 + (0.0 if np.isnan(r) else r)
        valori.append(v)
        prec = s
    val = pd.Series(valori, index=r1.index)
    guad = v - base if prec != "liquidita" else 0.0
    return Esito(val, ordini, tasse, v - ALIQUOTA * max(guad, 0.0))


def tenuto(r: pd.Series, capitale: float = 10_000.0, ordine: float = ORDINE_USD) -> Esito:
    v = (capitale - ordine) * (1 + r.fillna(0.0)).cumprod()
    fin = v.iloc[-1]
    return Esito(v, 1, 0.0, fin - ALIQUOTA * max(fin - capitale, 0.0))


def pari_rischio(r: pd.Series, vol_obiettivo: float, tasso: pd.Series, capitale: float = 10_000.0) -> Esito:
    """SPY scalato alla volatilità della strategia: sotto 1 il resto in liquidità a zero, sopra 1 finanziato."""
    k = vol_obiettivo / (r.std() * np.sqrt(252))
    t = tasso.reindex(r.index).ffill().fillna(0.0)
    rr = k * r.fillna(0.0) - max(k - 1, 0.0) * (t + SPREAD_FIN) / 252
    e = tenuto(rr, capitale)
    e.cambi = [round(float(k), 2)]
    return e


def _tassa_anno(guadagno: float, riporti: list, anno: int) -> tuple[float, list]:
    riporti = [(a, x) for a, x in riporti if anno - a <= ANNI_RIPORTO and x > 0]
    if guadagno <= 0:
        return 0.0, riporti + ([(anno, -guadagno)] if guadagno < 0 else [])
    resto, nuovi = guadagno, []
    for a, x in sorted(riporti):
        usato = min(x, resto)
        resto -= usato
        if x - usato > 0:
            nuovi.append((a, x - usato))
    return ALIQUOTA * resto, nuovi


def simula_put(r_put: pd.Series, capitale: float = 10_000.0, costo: float = COSTO_PUT) -> Esito:
    """Indice PUT meno i costi; tasse ogni fine anno sul risultato netto (redditi diversi, riporto 4 anni)."""
    r = r_put.fillna(0.0) - costo / 252
    v, inizio_anno, riporti, tasse, valori = capitale, capitale, [], 0.0, []
    anni = r.index.year
    for i, d in enumerate(r.index):
        if i and anni[i] != anni[i - 1]:
            t, riporti = _tassa_anno(v - inizio_anno, riporti, int(anni[i - 1]))
            v -= t
            tasse += t
            inizio_anno = v
        v *= 1 + r.iloc[i]
        valori.append(v)
    t, _ = _tassa_anno(v - inizio_anno, riporti, int(anni[-1]))
    return Esito(pd.Series(valori, index=r.index), 24 * len(set(anni)), tasse + t, v - t)


def misure(e: Esito, capitale: float, fx: pd.Series | None = None) -> dict:
    v = e.valore
    r = v.pct_change().dropna()
    anni = (v.index[-1] - v.index[0]).days / 365.25
    out = {"dal": str(v.index[0].date()), "al": str(v.index[-1].date()),
           "rendimento_annuo": round(float((v.iloc[-1] / capitale) ** (1 / anni) - 1), 4),
           "rendimento_annuo_dopo_tasse": round(float((e.finale_dopo_tasse / capitale) ** (1 / anni) - 1), 4),
           "volatilita": round(float(r.std() * np.sqrt(252)), 4),
           "sharpe": round(float(r.mean() / r.std() * np.sqrt(252)), 2) if r.std() > 0 else 0.0,
           "max_drawdown": round(float((v / v.cummax() - 1).min()), 4),
           "ordini_anno": round(e.ordini / anni, 1)}
    if fx is not None:
        f = fx.reindex(v.index).ffill().bfill()
        eur = v / f
        eur = eur / eur.iloc[0] * BASE_EUR
        out["max_drawdown_eur_pct"] = round(float((eur / eur.cummax() - 1).min()), 4)
        out["perdita_massima_eur_per_10000"] = round(float((eur.cummax() - eur).max()))
    return out


def verdetto(s: dict, spy: dict, pari: dict) -> dict:
    regola = s["sharpe"] >= spy["sharpe"] - 0.10 and s["max_drawdown"] > spy["max_drawdown"]
    batte = s["rendimento_annuo_dopo_tasse"] > spy["rendimento_annuo_dopo_tasse"]
    batte_pari = s["rendimento_annuo_dopo_tasse"] > pari["rendimento_annuo_dopo_tasse"]
    esito = ("promossa" if regola and batte and batte_pari else
             "vince solo perché rischia di più" if batte and not batte_pari else "bocciata")
    return {"regola_13_12": regola, "batte_spy_dopo_tasse": batte, "batte_spy_pari_rischio": batte_pari,
            "esito": esito}


def confronta(nome: str, e: Esito, r_spy: pd.Series, tasso: pd.Series, fx: pd.Series | None) -> dict:
    cap = 10_000.0
    s = misure(e, cap, fx)
    spy = misure(tenuto(r_spy.loc[e.valore.index], cap), cap, fx)
    pr = pari_rischio(r_spy.loc[e.valore.index], s["volatilita"], tasso, cap)
    pari = misure(pr, cap, fx) | {"scala": pr.cambi[0]}
    return {"variante": nome, **s, "spy": spy, "spy_pari_rischio": pari, **verdetto(s, spy, pari)}


def _cambio() -> pd.Series:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    testo = urlopen(Request(BCE, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode()
    df = pd.read_csv(io.StringIO(testo))
    return pd.Series(df["OBS_VALUE"].to_numpy(float), index=pd.to_datetime(df["TIME_PERIOD"])).sort_index()


def _yahoo(simbolo: str) -> pd.Series:  # pragma: no cover - rete
    import yfinance as yf
    d = yf.download(simbolo, start="1999-01-01", auto_adjust=True, progress=False)["Close"]
    return (d.iloc[:, 0] if isinstance(d, pd.DataFrame) else d).dropna()


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    from desk import fonti_quant as fq
    sat = pd.read_csv(SATELLITE, parse_dates=["data"], index_col="data")
    spy = sat["spy"].dropna()
    spy = spy[spy.diff().fillna(1) != 0]  # feste USA col prezzo ripetuto
    r = spy.pct_change().dropna()
    tasso = sat["irx"].reindex(r.index).ffill() / 100
    note = []
    try:
        fx = _cambio()
    except Exception as ex:
        fx = sat["fx"].dropna()
        note.append(f"cambio BCE non raggiunto ({ex}): cambio del file satellite, dal 2003-12")
    try:
        put = fq.serie_indice_cboe(fq._scarica(fq.CBOE_INDICI.format(nome="PUT")).decode("utf-8", "replace"))
        fonte_put = "CBOE PUT_History.csv"
    except Exception as ex:
        put = _yahoo("^PUT")
        fonte_put = f"Yahoo ^PUT (CBOE non raggiunto: {ex})"
    r2 = rendimento_leva(r, tasso)
    segnali = {"T": tendenza(spy).reindex(r.index), "V": vol_bassa(r)}
    segnali["TV"] = segnali["T"] & segnali["V"]
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "note": note,
           "fonte_put": fonte_put, "modello": {"spread_finanziamento": SPREAD_FIN, "ter_2x": TER_2X,
                                              "ordine_usd": ORDINE_USD, "scarto": SCARTO, "costo_put": COSTO_PUT},
           "leva": [], "put": [], "dbpg": {}}
    for dal in ["2000-01-01", "2010-01-01"]:
        idx = r.loc[dal:].index
        for nome, acc, spento in [("T", segnali["T"], "uno"), ("T0", segnali["T"], "liquidita"),
                                  ("V", segnali["V"], "uno"), ("TV", segnali["TV"], "uno")]:
            e = simula_leva(r.loc[idx], r2.loc[idx], acc.loc[idx], spento)
            out["leva"].append(confronta(nome, e, r, tasso, fx))
        e = tenuto(r2.loc[idx])
        out["leva"].append(confronta("2x_sempre", e, r, tasso, fx))
    # prezzi sul calendario di SPY prima del rendimento (mai filtrare i rendimenti: si perdono sedute)
    rp = put.reindex(put.index.union(r.index)).ffill().reindex(r.index).pct_change().dropna()
    for dal in ["2000-01-01", "2010-01-01"]:
        out["put"].append(confronta("P", simula_put(rp.loc[dal:]), r, tasso, fx))
    try:  # ETF vero dal 2010, in dollari
        dbpg = _yahoo("DBPG.DE")
        f = fx.reindex(dbpg.index).ffill()
        usd = (dbpg * f).dropna()
        # prezzi portati sul calendario USA prima del rendimento: così non si perdono le sedute solo di Xetra
        rv = usd.reindex(usd.index.union(r.index)).ffill().reindex(r.index).loc[usd.index[0]:].pct_change().dropna()
        comune = rv.index[rv.index >= rv.index[0] + pd.Timedelta(days=30)]
        mod = (1 + r2.loc[comune]).prod() ** (252 / len(comune)) - 1
        vero = (1 + rv.loc[comune]).prod() ** (252 / len(comune)) - 1
        r2v = r2.copy()
        r2v.loc[comune] = rv.loc[comune]
        e = simula_leva(r.loc[comune], r2v.loc[comune], segnali["T"].loc[comune], "uno")
        out["dbpg"] = {"dal": str(comune[0].date()), "modello_annuo": round(float(mod), 4),
                       "vero_annuo": round(float(vero), 4), "T_con_etf_vero": confronta("T_vero", e, r, tasso, fx)}
    except Exception as ex:
        out["dbpg"] = {"errore": str(ex)}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for x in out["leva"] + out["put"]:
        print(x["variante"], x["dal"], x["rendimento_annuo_dopo_tasse"], x["sharpe"], x["max_drawdown"], x["esito"])




def scomponi_scarto(prezzo_usd: pd.Series, r_modello: pd.Series, giorni_usa: pd.DatetimeIndex) -> dict:
    """Quanto dello scarto tra ETF vero e modello viene dai giorni persi: rendimento dagli estremi (tutti i giorni
    dell'ETF) contro rendimento sui soli giorni di borsa USA (come nel confronto di `main`)."""
    p = prezzo_usd.dropna()
    anni = (p.index[-1] - p.index[0]).days / 365.25
    estremi = (p.iloc[-1] / p.iloc[0]) ** (1 / anni) - 1
    rv = p.pct_change().dropna()
    solo_usa = (1 + rv[rv.index.isin(giorni_usa)]).prod() ** (1 / anni) - 1
    m = r_modello.loc[p.index[0]:p.index[-1]].iloc[1:]
    modello = (1 + m).prod() ** (1 / anni) - 1
    return {"vero_dagli_estremi": round(float(estremi), 4), "vero_solo_giorni_usa": round(float(solo_usa), 4),
            "modello": round(float(modello), 4)}


def dividendo_annuo(grezzo: pd.Series, rettificato: pd.Series) -> float:
    """Rendimento da dividendi medio annuo: differenza tra rendimento rettificato e rendimento del prezzo."""
    a, b = grezzo.dropna(), rettificato.dropna()
    anni = (a.index[-1] - a.index[0]).days / 365.25
    return float((b.iloc[-1] / b.iloc[0]) ** (1 / anni) - (a.iloc[-1] / a.iloc[0]) ** (1 / anni))


def scomposizione_dbpg() -> dict:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import yfinance as yf
    sat = pd.read_csv(SATELLITE, parse_dates=["data"], index_col="data")
    spy_adj = sat["spy"].dropna()
    spy_adj = spy_adj[spy_adj.diff().fillna(1) != 0]
    r = spy_adj.pct_change().dropna()
    tasso = sat["irx"].reindex(r.index).ffill() / 100
    out = {}
    raw = yf.download(["DBPG.DE", "XS2D.L", "SPY", "EURUSD=X"], start="2010-01-01", auto_adjust=False,
                      progress=False)
    chiusura, rett = raw["Close"], raw["Adj Close"]
    d = chiusura["DBPG.DE"].dropna()
    salti = d.pct_change().abs()
    out["frazionamenti"] = {"salto_giornaliero_massimo": round(float(salti.max()), 4),
                            "data": str(salti.idxmax().date()),
                            "rettificato_su_grezzo": round(float((rett["DBPG.DE"] / d).dropna().iloc[-1]), 4)}
    try:
        fx = _cambio()
        out["fonte_cambio"] = "BCE"
    except Exception:
        from .backtest import cambio_yahoo
        fx = cambio_yahoo("EURUSD=X", raw.xs("EURUSD=X", axis=1, level=1).dropna(subset=["Open"]))["Close"].dropna()
        out["fonte_cambio"] = "Yahoo EURUSD=X"
    usd = (d * fx.reindex(d.index).ffill()).dropna()
    usd = usd.loc[usd.index >= usd.index[0] + pd.Timedelta(days=30)]
    for nome, s, nota in [("dbpg_in_dollari", usd, "Xetra in euro, portato in dollari con il cambio"),
                          ("xs2d_londra_usd", chiusura["XS2D.L"].dropna(), "stesso fondo, quotazione in dollari")]:
        if len(s) > 250:
            for sped, spread, ter in [("modello", SPREAD_FIN, TER_2X), ("senza_costi", 0.0, 0.0)]:
                m = rendimento_leva(r, tasso, spread=spread, ter=ter)
                out.setdefault(nome, {"nota": nota})[sped] = scomponi_scarto(s, m, r.index)
    eur_dbpg = d.loc[usd.index[0]:]
    anni = (eur_dbpg.index[-1] - eur_dbpg.index[0]).days / 365.25
    out["dbpg_in_euro_annuo"] = round(float((eur_dbpg.iloc[-1] / eur_dbpg.iloc[0]) ** (1 / anni) - 1), 4)
    dy = dividendo_annuo(chiusura["SPY"], rett["SPY"])
    out["dividendo_spy_annuo"] = round(dy, 4)
    out["ritenuta_dividendi_2x"] = {"al_30": round(2 * 0.30 * dy, 4), "al_15": round(2 * 0.15 * dy, 4)}
    out["ter_spy_contato_due_volte_nel_modello"] = 2 * 0.000945
    return out


def main_scomposizione() -> None:  # pragma: no cover
    dati = json.loads(FILE.read_text()) if FILE.exists() else {}
    dati["scomposizione_dbpg"] = scomposizione_dbpg()
    FILE.write_text(json.dumps(dati, indent=1, ensure_ascii=False))
    print(json.dumps(dati["scomposizione_dbpg"], indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    import sys
    main_scomposizione() if "scomposizione" in sys.argv else main()
