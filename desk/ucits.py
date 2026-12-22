"""Le promosse per un conto piccolo eseguite sugli ETF UCITS (scheda di gennaio).

Un residente UE cliente al dettaglio di IBKR non può comprare gli ETF quotati negli USA (niente KID, regole PRIIPs):
può comprare gli equivalenti UCITS quotati in Europa o le opzioni quotate sugli ETF USA. Qui si misura quanto cambia
il backtest se la stessa regola, con i pesi del motore calcolati sui dati USA, si esegue sull'ETF UCITS:

- **USA**: pesi del motore × rendimenti dell'ETF USA, costi della scheda (il riferimento, sullo stesso periodo);
- **UCITS**: gli stessi pesi, decisi alla chiusura USA di d, si eseguono alla chiusura europea del giorno dopo
  (la borsa europea chiude prima di quella USA), sui rendimenti in euro dell'ETF UCITS, con le commissioni IBKR
  Xetra a scaglioni sul capitale dato (0,05% con minimo 1,25 € per ordine) più uno spread stimato.

Il periodo comune parte dal primo giorno in cui tutti gli UCITS hanno prezzi. Il cambio euro/dollaro entra nei
rendimenti UCITS (sono in euro): è il rischio vero di un conto in euro.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ANNO = 252
FILE = Path("dati/backtest/ucits.json")

# Equivalenti UCITS (o ETP europei con KID) per i simboli USA delle promosse. Il primo che ha prezzi vince.
EQUIVALENTI = {
    "SPY": ["SXR8.DE", "CSPX.L"],                 # iShares Core S&P 500 UCITS (Acc)
    "IEF": ["SXRM.DE", "IBTM.L", "CBU0.L"],       # iShares $ Treasury Bond 7-10yr UCITS
    "TQQQ": ["LQQ.PA", "QQQ3.L"],                 # Amundi Nasdaq-100 Daily 2x Leveraged UCITS; WisdomTree 3x (ETP)
    "XLK": ["ZPDT.DE"], "XLF": ["ZPDF.DE"], "XLE": ["ZPDE.DE"], "XLV": ["ZPDH.DE"], "XLI": ["ZPDI.DE"],
    "XLY": ["ZPDD.DE"], "XLP": ["ZPDS.DE"], "XLU": ["ZPDU.DE"], "XLB": ["ZPDM.DE"],   # SPDR S&P US Select Sector UCITS
}
SCHEDE = ["2026-12-13-rsi2-sp500", "2026-12-13-filtro-200-giorni-nasdaq-leva", "2026-12-13-regime-macro-azioni",
          "2026-12-21-spy-volume-short-finra", "2026-12-20-settori-bassa-volatilita"]
LISTINO_XETRA = {"percentuale_bps": 5.0, "minimo_eur": 1.25}
SPREAD_BPS = {"SXR8.DE": 2.0, "CSPX.L": 2.0}       # gli altri: SPREAD_BPS_ALTRI
SPREAD_BPS_ALTRI = 8.0


def costo_bps(capitale_eur: float, gambe: int, spread_bps: float, listino: dict = LISTINO_XETRA) -> float:
    """Costo per unità scambiata: commissione a scaglioni su un ordine da capitale/gambe, più lo spread."""
    ordine = capitale_eur / max(gambe, 1)
    commissione = max(listino["percentuale_bps"], listino["minimo_eur"] / ordine * 10_000)
    return commissione + spread_bps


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
    ret = prezzi.pct_change(fill_method=None).reindex(w.index)[w.columns].fillna(0.0)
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


def confronta(tenuti_usa: pd.DataFrame, prezzi_usa: pd.DataFrame, prezzi_eu: pd.DataFrame, mappa: dict[str, str],
              costo_usa: float, costo_eu: float) -> dict:
    """Stessi pesi del motore: eseguiti sull'ETF USA o, un giorno dopo, sull'UCITS; stesso periodo comune."""
    negoziabili = [c for c in tenuti_usa.columns if c in mappa]
    t = tenuti_usa[negoziabili]
    eu = prezzi_eu[[mappa[c] for c in negoziabili]].dropna(how="any")
    inizio = max(eu.index[0], t.dropna(how="all").index[0])
    t_eu = tenuti_in_europa(decisi(t), eu.index).rename(columns=mappa)
    r_eu = rendimenti(t_eu[t_eu.index >= inizio], eu, costo_eu)
    r_us = rendimenti(t[t.index >= inizio], prezzi_usa, costo_usa)
    usa, ucits = riassunto(r_us), riassunto(r_eu)
    d = None if usa["sharpe"] is None or ucits["sharpe"] is None else ucits["sharpe"] - usa["sharpe"]
    return {"mappa": {k: mappa[k] for k in negoziabili}, "usa": usa, "ucits": ucits, "scarto_sharpe": d,
            "costo_usa_bps": costo_usa, "costo_ucits_bps": round(costo_eu, 2)}


# --- rete (solo nelle Actions del repo pubblico) ------------------------------------------------------------------

def _scarica(simbolo: str) -> pd.Series | None:  # pragma: no cover - rete
    import yfinance as yf

    df = yf.download(simbolo, period="max", auto_adjust=True, progress=False)
    if df is None or df.empty:
        return None
    c = df["Close"]
    if isinstance(c, pd.DataFrame):
        c = c.iloc[:, 0]
    c.index = pd.to_datetime(c.index).tz_localize(None)
    c = c.dropna()
    return c if len(c) > 500 else None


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


def esegui(capitale_eur: float = 1000.0) -> dict:  # pragma: no cover - rete
    registro = json.loads(Path("dati/paper/registro.json").read_text(encoding="utf-8"))
    cache: dict[str, pd.Series | None] = {}
    righe = []
    for nome in SCHEDE:
        try:
            tenuti, prezzi, costo_usa = _tenuti(nome, registro[nome]["parametri"])
            negoziabili = [c for c in tenuti.columns if c in EQUIVALENTI]
            viste = set()
            for scelta in range(2):   # 0: il primo UCITS con prezzi; 1: l'alternativa, se c'è
                mappa = {}
                for c in negoziabili:
                    alternative = EQUIVALENTI[c][scelta:] + EQUIVALENTI[c][:scelta]
                    for a in alternative:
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
                spread = max(SPREAD_BPS.get(a, SPREAD_BPS_ALTRI) for a in mappa.values())
                gambe = max(1, int(round(tenuti[negoziabili].gt(0).sum(axis=1).replace(0, np.nan).median())))
                esito = confronta(tenuti, prezzi, prezzi_eu, mappa, costo_usa, costo_bps(capitale_eur, gambe, spread))
                righe.append({"scheda": nome, "gambe": gambe, **esito})
        except Exception as e:  # noqa: BLE001 - una scheda che non gira non ferma le altre
            righe.append({"scheda": nome, "errore": str(e)[:200]})
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "capitale_eur": capitale_eur,
           "listino_xetra": LISTINO_XETRA, "confronti": righe}
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


if __name__ == "__main__":  # pragma: no cover
    for x in esegui()["confronti"]:
        if "errore" in x:
            print(x["scheda"], "ERRORE", x["errore"])
        else:
            print(x["scheda"], x["mappa"], round(x["usa"]["sharpe"], 2), "→", round(x["ucits"]["sharpe"], 2),
                  f"costo UCITS {x['costo_ucits_bps']} pb")
    sys.exit(0)
