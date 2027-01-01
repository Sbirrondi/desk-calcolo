"""Le promosse per un conto piccolo eseguite sugli ETF UCITS (scheda di gennaio) e il loro paper.

Un residente UE cliente al dettaglio di IBKR non può comprare gli ETF quotati negli USA (niente KID, regole PRIIPs):
può comprare gli equivalenti UCITS quotati in Europa o le opzioni quotate sugli ETF USA. Qui si misura quanto cambia
il backtest se la stessa regola, con i pesi del motore calcolati sui dati USA, si esegue sull'ETF UCITS:

- **USA**: pesi del motore × rendimenti dell'ETF USA, costi della scheda (il riferimento, sullo stesso periodo);
- **UCITS**: gli stessi pesi, decisi alla chiusura USA di d, si eseguono alla chiusura europea del giorno dopo
  (la borsa europea chiude prima di quella USA), con le commissioni IBKR a scaglioni della borsa di quotazione
  (Xetra: 0,05%, minimo 1,25 € più circa 0,94 € di tasse di borsa e compensazione; Londra, quote in dollari: 0,05%, minimo 1,70 $) sul capitale dato, più uno spread.

Ogni risultato c'è due volte: nella valuta dello strumento (USA contro UCITS: pesa solo l'esecuzione) e in euro
(il conto del PM: pesa anche il cambio, uguale per chi compra la quota in dollari o in euro dello stesso fondo).

`--paper` tiene il paper della versione UCITS, separato dal campionato: stessi pesi del motore, eseguiti in Europa
il giorno dopo, curva in euro da 1.000 € dal primo giorno registrato in `dati/backtest/ucits_paper.json`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ANNO = 252
FILE = Path("dati/backtest/ucits.json")
FILE_PAPER = Path("dati/backtest/ucits_paper.json")

# Equivalenti UCITS (o ETP europei con KID): una lista sola, `config/equivalenti_ue.yaml` (ticker, ISIN, valuta).
# Per ogni simbolo USA prima la quota in dollari (stessa valuta dell'ETF USA: si misura solo l'esecuzione), poi le
# altre; il paper usa la prima.
FILE_EQUIVALENTI = Path("config/equivalenti_ue.yaml")


def carica_equivalenti(percorso: Path = FILE_EQUIVALENTI) -> tuple[dict[str, list[str]], dict[str, str]]:
    import yaml

    d = yaml.safe_load(percorso.read_text(encoding="utf-8")) or {}
    mappa, valute = {}, {}
    for usa, voci in (d.get("equivalenti") or {}).items():
        voci = sorted(voci, key=lambda v: v.get("valuta") != "USD")
        mappa[str(usa).upper()] = [v["ticker"] for v in voci]
        valute.update({v["ticker"]: v.get("valuta") or "EUR" for v in voci})
    return mappa, valute


def per_il_paper(percorso: Path = FILE_EQUIVALENTI) -> dict[str, list[str]]:
    """Per il paper UCITS prima la voce con `paper: true` (quota piccola, comprabile con poche centinaia di euro:
    B-201 del 22/12), poi le altre nell'ordine del file. Il confronto storico resta su `carica_equivalenti`."""
    import yaml

    d = yaml.safe_load(percorso.read_text(encoding="utf-8")) or {}
    return {str(usa).upper(): [v["ticker"] for v in sorted(voci, key=lambda v: not v.get("paper"))]
            for usa, voci in (d.get("equivalenti") or {}).items()}


try:
    EQUIVALENTI, VALUTE = carica_equivalenti()
    PAPER = per_il_paper()
except FileNotFoundError:  # pragma: no cover - fuori dalla radice del repo
    EQUIVALENTI, VALUTE = {}, {}
    PAPER = {}
SCHEDE = ["2026-12-13-rsi2-sp500", "2026-12-13-filtro-200-giorni-nasdaq-leva", "2026-12-13-regime-macro-azioni",
          "2026-12-21-spy-volume-short-finra", "2026-12-20-settori-bassa-volatilita"]
SCHEDE_PAPER = SCHEDE[1:]   # RSI2 non regge l'esecuzione il giorno dopo (scheda di gennaio, 22/12)
# Listino IBKR Pro a scaglioni, letto il 22/12/2026 (interactivebrokers.co.uk, commissions-stocks-europe).
LISTINI = {"xetra": {"bps": 5.0, "minimo": 2.19, "valuta": "EUR"},  # 1,25 € + tasse Xetra ≈ 0,94 € (22/12)
           "londra_usd": {"bps": 5.0, "minimo": 1.70, "valuta": "USD"},
           "parigi": {"bps": 5.0, "minimo": 1.25, "valuta": "EUR"},    # Euronext: stesso schema, da verificare
           "milano": {"bps": 5.0, "minimo": 2.72, "valuta": "EUR"}}    # Borsa Italiana: 1,25 € + borsa 1,20 € + compensazione 0,265 € (22/12)
EURUSD = 1.17
SPREAD_BPS = {"SXR8.DE": 2.0, "CSPX.L": 2.0, "IDTM.L": 4.0, "IBTM.MI": 4.0}
SPREAD_BPS_ALTRI = 8.0
# Serie Yahoo con difetti trovati dalla diagnosi del 22/12 (dati/backtest/ucits_diagnosi.json), fissati prima di
# rifare i conti: SXR8.DE ha un salto falso il 1/11/2010 (2010: -14% contro +11% di CSPX, stesso fondo) e parte
# dal 2011; LQQ.PA ha un raddoppio falso il 2/1/2015 e correlazione 0,48 con due volte il Nasdaq-100: esclusa.
SERIE_DAL = {"SXR8.DE": "2011-01-01"}
SERIE_ESCLUSE = {"LQQ.PA"}
USA = set(EQUIVALENTI)


def borsa(simbolo: str) -> str:
    return ("londra_usd" if simbolo.endswith(".L") else "parigi" if simbolo.endswith(".PA")
            else "milano" if simbolo.endswith(".MI") else "xetra")


def valuta(simbolo: str) -> str:
    return "USD" if simbolo in USA else VALUTE.get(simbolo) or LISTINI[borsa(simbolo)]["valuta"]


def costo_bps(capitale_eur: float, gambe: int, simbolo: str, eurusd: float = EURUSD) -> float:
    """Costo per unità scambiata: commissione a scaglioni della borsa su un ordine da capitale/gambe, più lo spread."""
    l = LISTINI[borsa(simbolo)]
    minimo_eur = l["minimo"] / eurusd if l["valuta"] == "USD" else l["minimo"]
    ordine = capitale_eur / max(gambe, 1)
    return max(l["bps"], minimo_eur / ordine * 10_000) + SPREAD_BPS.get(simbolo, SPREAD_BPS_ALTRI)


def in_euro(prezzi: pd.DataFrame, fx: pd.Series | None) -> pd.DataFrame:
    """Prezzi in euro: le colonne in dollari si dividono per EURUSD (dollari per un euro) dello stesso giorno."""
    if fx is None:
        return prezzi
    out = prezzi.copy()
    f = fx.reindex(fx.index.union(prezzi.index)).ffill().reindex(prezzi.index)
    for c in prezzi.columns:
        if valuta(c) == "USD":
            out[c] = prezzi[c] / f
    return out


def decisi(tenuti: pd.DataFrame) -> pd.DataFrame:
    """Dai pesi tenuti in ogni seduta USA (decisi alla chiusura prima) ai pesi decisi alla chiusura di ogni seduta."""
    return tenuti.shift(-1).iloc[:-1]


def tenuti_in_europa(decisi_usa: pd.DataFrame, giorni_eu: pd.DatetimeIndex) -> pd.DataFrame:
    """Pesi tenuti in ogni seduta europea: eseguiti alla chiusura europea del primo giorno dopo la decisione USA,
    quindi tenuti dalla seduta successiva."""
    d = decisi_usa.copy()
    d.index = d.index + pd.Timedelta(days=1)        # la decisione della sera di d si esegue da d+1
    eseguiti = d.reindex(d.index.union(giorni_eu)).ffill().reindex(giorni_eu)
    return eseguiti.shift(1)


def rendimenti(tenuti: pd.DataFrame, prezzi: pd.DataFrame, costo: float) -> pd.Series:
    w = tenuti.dropna(how="all").fillna(0.0)
    # 23/12: con più borse un titolo è vuoto nei giorni di festa della sua borsa; senza riempimento il rendimento della
    # seduta dopo diventava NaN → 0 e si perdeva (es. le quotazioni di Londra dopo i bank holiday).
    ret = prezzi.ffill(limit=5).pct_change(fill_method=None).reindex(w.index)[w.columns].fillna(0.0)
    giro = w.diff().abs().sum(axis=1)
    giro.iloc[0] = w.iloc[0].abs().sum()
    return (w * ret).sum(axis=1) - giro * costo / 10_000


def riassunto(r: pd.Series) -> dict:
    r = r.dropna()
    if len(r) < 2:
        return {"sharpe": None, "rendimento_annuo": None, "max_drawdown": None, "sedute": len(r)}
    v = (1 + r).cumprod()
    sd = r.std(ddof=1)
    anni = len(r) / ANNO
    return {"sharpe": float(r.mean() / sd * np.sqrt(ANNO)) if sd > 0 else None,
            "rendimento_annuo": float(v.iloc[-1] ** (1 / anni) - 1), "max_drawdown": float((v / v.cummax() - 1).min()),
            "sedute": len(r), "dal": str(r.index[0].date()), "al": str(r.index[-1].date())}


def _scarto(a: dict, b: dict):
    return None if a["sharpe"] is None or b["sharpe"] is None else b["sharpe"] - a["sharpe"]


def confronta(tenuti_usa: pd.DataFrame, prezzi_usa: pd.DataFrame, prezzi_eu: pd.DataFrame, mappa: dict[str, str],
              costo_usa: float, costo_eu: float, fx: pd.Series | None = None) -> dict:
    """Stessi pesi del motore: eseguiti sull'ETF USA o, un giorno dopo, sull'UCITS; stesso periodo comune.
    Nella valuta dello strumento e, se c'è il cambio, in euro."""
    negoziabili = [c for c in tenuti_usa.columns if c in mappa]
    t = tenuti_usa[negoziabili]
    eu = prezzi_eu[[mappa[c] for c in negoziabili]].dropna(how="any")
    inizio = max(eu.index[0], t.dropna(how="all").index[0])
    t_eu = tenuti_in_europa(decisi(t), eu.index).rename(columns=mappa)
    t_eu, t_us = t_eu[t_eu.index >= inizio], t[t.index >= inizio]
    usa = riassunto(rendimenti(t_us, prezzi_usa, costo_usa))
    ucits = riassunto(rendimenti(t_eu, eu, costo_eu))
    out = {"mappa": {k: mappa[k] for k in negoziabili}, "usa": usa, "ucits": ucits, "scarto_sharpe": _scarto(usa, ucits),
           "valuta_ucits": sorted({valuta(a) for a in mappa.values()}), "costo_usa_bps": costo_usa,
           "costo_ucits_bps": round(costo_eu, 2)}
    if fx is not None:
        usa_eur = riassunto(rendimenti(t_us, in_euro(prezzi_usa[negoziabili], fx), costo_usa))
        ucits_eur = riassunto(rendimenti(t_eu, in_euro(eu, fx), costo_eu))
        out.update(usa_eur=usa_eur, ucits_eur=ucits_eur, scarto_sharpe_eur=_scarto(usa_eur, ucits_eur))
    return out


def curva_paper(tenuti_eu: pd.DataFrame, prezzi_eur: pd.DataFrame, dal: str, costo: float,
                capitale: float = 1000.0) -> dict:
    """Paper della versione UCITS: dalla seduta dopo `dal`, 1.000 € in euro, costi sul cambio dei pesi."""
    t = tenuti_eu[tenuti_eu.index > pd.Timestamp(dal)]
    if t.dropna(how="all").empty:
        return {"dal": dal, "curva": [], "rendimento": None, "max_drawdown": None, "trade": 0}
    r = rendimenti(t, prezzi_eur, costo)
    v = capitale * (1 + r).cumprod()
    w = t.fillna(0.0)
    aperture = int(((w > 0) & (w.shift(1).fillna(0.0) <= 0)).sum().sum())
    return {"dal": dal, "curva": [[str(g.date()), round(float(x), 2)] for g, x in v.items()],
            "rendimento": float(v.iloc[-1] / capitale - 1), "max_drawdown": float((v / v.cummax() - 1).min()),
            "trade": aperture}


def posizione(decisi_usa: pd.DataFrame, mappa: dict[str, str]) -> str:
    """Pesi decisi all'ultima chiusura USA, con i nomi UCITS: quello che si terrebbe dopo la prossima chiusura europea."""
    if decisi_usa.empty:
        return "n.d."
    ultimo = decisi_usa.iloc[-1]
    parti = [f"lungo {mappa.get(c, c)} {w:.0%}" for c, w in ultimo.items() if c in mappa and w > 0.001]
    return ", ".join(parti) or "liquidità"


# --- diagnosi delle serie: stesso fondo su due borse ------------------------------------------------------------

def diagnosi_coppia(a: pd.Series, b: pd.Series, anni: int = 5) -> dict:
    """Due serie in euro dello stesso fondo (o di un fondo e del suo riferimento): sedute presenti in una sola,
    prezzi fermi, salti oltre il 15%, correlazione giornaliera e settimanale, rendimento annuo e Sharpe di ciascuna
    sul periodo comune. Ultimi `anni` anni per le sedute; tutto il periodo comune per il resto."""
    a, b = a.dropna(), b.dropna()
    dal = max(a.index[0], b.index[0])
    a, b = a[a.index >= dal], b[b.index >= dal]
    recenti = a.index[-1] - pd.DateOffset(years=anni)
    sa, sb = set(a.index[a.index >= recenti]), set(b.index[b.index >= recenti])
    comuni = a.index.intersection(b.index)
    ra, rb = a.pct_change(fill_method=None).dropna(), b.pct_change(fill_method=None).dropna()

    def fermi(r):
        return int((r == 0).sum())

    def salti(r):
        return [str(d.date()) for d in r.index[r.abs() > 0.15]][:10]

    rc_a, rc_b = a.reindex(comuni).pct_change().dropna(), b.reindex(comuni).pct_change().dropna()
    wa, wb = a.resample("W-FRI").last().pct_change().dropna(), b.resample("W-FRI").last().pct_change().dropna()
    w = pd.concat([wa, wb], axis=1, join="inner")
    return {"dal": str(dal.date()), "solo_a": len(sa - sb), "solo_b": len(sb - sa),
            "esempi_solo_a": sorted(str(d.date()) for d in sa - sb)[-5:],
            "esempi_solo_b": sorted(str(d.date()) for d in sb - sa)[-5:],
            "fermi_a": fermi(ra), "fermi_b": fermi(rb), "quota_fermi_a": round(fermi(ra) / max(len(ra), 1), 4),
            "quota_fermi_b": round(fermi(rb) / max(len(rb), 1), 4), "salti_a": salti(ra), "salti_b": salti(rb),
            "correlazione_giornaliera": float(rc_a.corr(rc_b)), "correlazione_settimanale": float(w.iloc[:, 0].corr(w.iloc[:, 1])),
            "a": riassunto(ra), "b": riassunto(rb),
            "per_anno": {str(y): [round(float(g.iloc[-1, 0] / g.iloc[0, 0] - 1), 4), round(float(g.iloc[-1, 1] / g.iloc[0, 1] - 1), 4)]
                         for y, g in pd.concat([a, b], axis=1, join="inner").groupby(lambda d: d.year) if len(g) > 20}}


def diagnosi_cambio(usd_line: pd.Series, eur_line: pd.Series, fx: pd.Series) -> dict:
    """Quale chiusura del cambio allinea meglio la quota in dollari a quella in euro: dello stesso giorno o del
    giorno prima (Yahoo data EURUSD=X a mezzanotte UTC)."""
    out = {}
    for nome, f in (("stesso_giorno", fx), ("giorno_prima", fx.shift(1)), ("giorno_dopo", fx.shift(-1))):
        conv = usd_line / f.reindex(
            f.index.union(usd_line.index)).ffill().reindex(usd_line.index)
        c = pd.concat([conv.pct_change(), eur_line.pct_change()], axis=1, join="inner").dropna()
        out[nome] = {"correlazione": float(c.iloc[:, 0].corr(c.iloc[:, 1])),
                     "scarto_giornaliero_bps": float((c.iloc[:, 0] - c.iloc[:, 1]).std() * 10_000)}
    return out


# --- rete (solo nelle Actions del repo pubblico) ------------------------------------------------------------------

def pulisci(simbolo: str, c: pd.Series | None) -> pd.Series | None:
    """Applica SERIE_ESCLUSE e SERIE_DAL a una serie scaricata."""
    if c is None or simbolo in SERIE_ESCLUSE:
        return None
    if simbolo in SERIE_DAL:
        c = c[c.index >= pd.Timestamp(SERIE_DAL[simbolo])]
    return c


def _scarica(simbolo: str, grezza: bool = False) -> pd.Series | None:  # pragma: no cover - rete
    import yfinance as yf

    df = yf.download(simbolo, period="max", auto_adjust=True, progress=False)
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df = df.droplevel(1, axis=1)
    from .backtest import cambio_yahoo
    c = cambio_yahoo(simbolo, df)["Close"]
    c.index = pd.to_datetime(c.index).tz_localize(None)
    c = c.dropna()
    if not grezza and "=" not in simbolo:
        from .backtest import rammenda_yahoo
        c = rammenda_yahoo(simbolo, c)
    if not grezza:
        c = pulisci(simbolo, c)
    return c if c is not None and len(c) > 500 else None


def _tenuti(nome: str, parametri: dict):  # pragma: no cover - rete
    from . import backtest as bt
    from . import portafogli as pf

    s = bt.leggi_strategia(Path(f"idee/strategie/{nome}.md").read_text(encoding="utf-8"))
    if isinstance(s, pf.StrategiaMulti):
        c = pf.carica(s)
        _, _, pesi = pf.rendimenti_multi(c, s, parametri)
        return pesi, c, float(s.costi_bps)
    c = bt.storico_yahoo(s.ticker)
    _, pos = bt.rendimenti(c, s, parametri)
    return pos.to_frame(s.ticker), c.to_frame(s.ticker), float(s.costi_bps)


def _gambe(tenuti: pd.DataFrame, negoziabili: list[str]) -> int:
    return max(1, int(round(tenuti[negoziabili].gt(0).sum(axis=1).replace(0, np.nan).median())))


def esegui(capitale_eur: float = 1000.0) -> dict:  # pragma: no cover - rete
    registro = json.loads(Path("dati/paper/registro.json").read_text(encoding="utf-8"))
    cache: dict[str, pd.Series | None] = {}
    fx = _scarica("EURUSD=X")
    righe = []
    for nome in SCHEDE:
        try:
            tenuti, prezzi, costo_usa = _tenuti(nome, registro[nome]["parametri"])
            negoziabili = [c for c in tenuti.columns if c in EQUIVALENTI]
            viste = set()
            for scelta in range(2):   # 0: il primo UCITS con prezzi; 1: l'alternativa, se c'è
                mappa = {}
                for c in negoziabili:
                    for a in EQUIVALENTI[c][scelta:] + EQUIVALENTI[c][:scelta]:
                        if a not in cache:
                            cache[a] = _scarica(a)
                        if cache[a] is not None:
                            mappa[c] = a
                            break
                chiave = tuple(sorted(mappa.items()))
                if chiave in viste:
                    continue
                viste.add(chiave)
                if len(mappa) < len(negoziabili):
                    righe.append({"scheda": nome, "errore": f"mancano gli UCITS per {sorted(set(negoziabili) - set(mappa))}"})
                    break
                prezzi_eu = pd.DataFrame({a: cache[a] for a in mappa.values()})
                gambe = _gambe(tenuti, negoziabili)
                costo = max(costo_bps(capitale_eur, gambe, a) for a in mappa.values())
                esito = confronta(tenuti, prezzi, prezzi_eu, mappa, costo_usa, costo, fx)
                righe.append({"scheda": nome, "gambe": gambe, **esito})
        except Exception as e:  # noqa: BLE001 - una scheda che non gira non ferma le altre
            righe.append({"scheda": nome, "errore": str(e)[:200]})
    from .backtest import STIMATE_TUTTE
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "capitale_eur": capitale_eur,
           "chiusure_stimate": {k: v for k, v in STIMATE_TUTTE.items() if k in str(righe)},
           "listini": LISTINI, "confronti": righe}
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


def esegui_paper(capitale_eur: float = 1000.0) -> dict:  # pragma: no cover - rete
    registro = json.loads(Path("dati/paper/registro.json").read_text(encoding="utf-8"))
    prima = json.loads(FILE_PAPER.read_text(encoding="utf-8")) if FILE_PAPER.is_file() else {}
    dal_prima = {k: v.get("dal") for k, v in (prima.get("strategie") or {}).items()}
    oggi = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    fx = _scarica("EURUSD=X")
    cache: dict[str, pd.Series | None] = {}
    strategie = {}
    for nome in SCHEDE_PAPER:
        voce = registro.get(nome) or {}
        if voce.get("lega") != "promosse" or voce.get("stato") != "attiva":
            continue
        dal = dal_prima.get(nome) or oggi
        try:
            tenuti, _, _ = _tenuti(nome, voce["parametri"])
            negoziabili = [c for c in tenuti.columns if c in EQUIVALENTI]
            m = {}
            for c in negoziabili:
                for a in PAPER.get(c) or EQUIVALENTI[c]:  # quota piccola prima (B-201)
                    if a not in cache:
                        cache[a] = _scarica(a)
                    if cache[a] is not None:
                        m[c] = a
                        break
            prezzi_eur = in_euro(pd.DataFrame({a: cache[a] for a in m.values()}), fx)
            d = decisi(tenuti[list(m)])
            t_eu = tenuti_in_europa(d, prezzi_eur.dropna(how="all").index).rename(columns=m)
            costo = max(costo_bps(capitale_eur, _gambe(tenuti, list(m)), a) for a in m.values())
            strategie[nome] = {**curva_paper(t_eu, prezzi_eur, dal, costo, capitale_eur), "mappa": m,
                               "costo_bps": round(costo, 2), "posizione_prossima": posizione(d, m)}
        except Exception as e:  # noqa: BLE001
            strategie[nome] = {"dal": dal, "errore": str(e)[:200]}
    from .backtest import STIMATE_TUTTE
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"),
           "chiusure_stimate": {k: v for k, v in STIMATE_TUTTE.items() if k in str(strategie)},
           "capitale_eur": capitale_eur,
           "nota": "Versione UCITS delle promosse: pesi del motore eseguiti in Europa il giorno dopo, in euro. "
                   "Separata dal campionato, che resta sugli ETF USA.", "strategie": strategie}
    FILE_PAPER.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


FILE_DIAGNOSI = Path("dati/backtest/ucits_diagnosi.json")
COPPIE = [("CSPX.L", "SXR8.DE", "S&P 500, stesso fondo IE00B5BMR087: Londra $ contro Xetra €"),
          ("IDTM.L", "IBTM.MI", "Treasury 7-10 anni, stesso fondo IE00B1FZS798: Londra $ contro Milano €"),
          ("QQQ3.L", "QQQ3.MI", "Nasdaq 3x WisdomTree: Londra $ contro Milano €")]


def esegui_diagnosi() -> dict:  # pragma: no cover - rete
    fx = _scarica("EURUSD=X")
    cache = {}

    def prezzi(s):
        if s not in cache:
            cache[s] = _scarica(s, grezza=True)
        return cache[s]

    righe = []
    for a, b, nota in COPPIE:
        pa, pb = prezzi(a), prezzi(b)
        if pa is None or pb is None:
            righe.append({"coppia": [a, b], "nota": nota, "errore": "serie mancante"})
            continue
        ea = pa / fx.reindex(fx.index.union(pa.index)).ffill().reindex(pa.index)
        righe.append({"coppia": [a, b], "nota": nota, **diagnosi_coppia(ea, pb), "cambio": diagnosi_cambio(pa, pb, fx)})
    # LQQ.PA (2x in euro) contro due volte il Nasdaq-100 in euro (QQQ convertito), giorno per giorno
    lqq, qqq = prezzi("LQQ.PA"), prezzi("QQQ")
    lev = None
    if lqq is not None and qqq is not None:
        q_eur = qqq / fx.reindex(fx.index.union(qqq.index)).ffill().reindex(qqq.index)
        rl = lqq.pct_change(fill_method=None)
        # prezzi sul calendario di Parigi prima del rendimento: niente rendimenti USA persi nelle feste francesi
        rq = q_eur.reindex(q_eur.index.union(rl.index)).ffill().reindex(rl.index).pct_change(fill_method=None)
        c = pd.concat([rl, 2 * rq], axis=1).dropna()
        dev = (c.iloc[:, 0] - c.iloc[:, 1]).abs()
        lev = {"dal": str(lqq.index[0].date()), "sedute": len(c), "salti_oltre_30": [str(d.date()) for d in rl.index[rl.abs() > 0.30]][:20],
               "giorni_scarto_oltre_10_punti": int((dev > 0.10).sum()),
               "peggiori": [[str(d.date()), round(float(x), 4)] for d, x in dev.sort_values().tail(8).items()],
               "correlazione": float(c.iloc[:, 0].corr(c.iloc[:, 1])), "lqq": riassunto(rl.dropna()),
               "due_volte_qqq_eur": riassunto(c.iloc[:, 1])}
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "coppie": righe, "lqq": lev}
    FILE_DIAGNOSI.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


if __name__ == "__main__":  # pragma: no cover
    if "--diagnosi" in sys.argv:
        print(json.dumps(esegui_diagnosi(), indent=1, ensure_ascii=False, default=float)[:6000])
        sys.exit(0)
    if "--paper" in sys.argv:
        for k, v in esegui_paper()["strategie"].items():
            print(k, v.get("errore") or (v.get("rendimento"), v.get("posizione_prossima")))
        sys.exit(0)
    for x in esegui()["confronti"]:
        if "errore" in x:
            print(x["scheda"], "ERRORE", x["errore"])
        else:
            print(x["scheda"], x["mappa"], round(x["usa"]["sharpe"], 2), "→", round(x["ucits"]["sharpe"], 2),
                  "| in euro", x.get("usa_eur", {}).get("sharpe"), "→", x.get("ucits_eur", {}).get("sharpe"),
                  f"costo UCITS {x['costo_ucits_bps']} pb")
    sys.exit(0)
