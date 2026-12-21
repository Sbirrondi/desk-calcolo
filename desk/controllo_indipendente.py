"""Controllo indipendente del Laboratorio (B-167).

Ricalcola da zero, senza usare `desk.backtest` né `desk.portafogli`, la walk-forward ancorata e lo Sharpe deflazionato
di tre strategie promosse, e li confronta con i numeri che il motore ha scritto in `dati/backtest/<scheda>.json`.

Scelte proprie, volutamente diverse dal motore dove il protocollo lo permette:
- RSI di Wilder «da manuale» (prima media semplice su `periodo` variazioni, poi lisciamento 1/periodo);
- portafogli a pesi bersaglio tenuti fissi tra un ribilancio e l'altro (nessuna deriva dei pesi);
- Sharpe deflazionato con la formula di Bailey e López de Prado (2014) scritta qui.
Il protocollo invece è lo stesso, perché il confronto abbia senso: 5 blocchi uguali per numero di sedute, i parametri
del blocco k scelti con lo Sharpe migliore su tutto il passato, posizione di t decisa alla chiusura di t-1, costi in
punti base per unità scambiata, tasso privo di rischio zero, 252 sedute l'anno.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

ANNO = 252
BLOCCHI = 5
SOGLIA_SCARTO = 0.05
EULERO = 0.5772156649015329
FILE = Path("dati/backtest/controllo_indipendente.json")


@dataclass
class Spec:
    scheda: str
    regola: str
    simboli: list[str]
    fissi: dict
    prove: dict
    costi_bps: float
    dal: str | None = None
    note: list[str] = field(default_factory=list)

    def combinazioni(self) -> list[dict]:
        chiavi = list(self.prove)
        return [{**self.fissi, **dict(zip(chiavi, v))} for v in itertools.product(*self.prove.values())]


STRATEGIE = [
    Spec("2026-12-13-rsi2-sp500", "rsi", ["SPY"], {"periodo": 2, "filtro": 200},
         {"entrata": [5, 10], "uscita": [60, 70]}, 5),
    Spec("2026-12-13-filtro-200-giorni-nasdaq-leva", "sopra_media", ["TQQQ"], {},
         {"finestra": [150, 200, 250]}, 10, dal="2010-03-01"),
    Spec("2026-12-20-settori-bassa-volatilita", "bassa_vol",
         ["XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"], {"primi": 3, "ribilancio": 21},
         {"finestra": [63, 126]}, 10, dal="2000-01-01"),
]


# --- indicatori e regole ---------------------------------------------------------------------------------------

def rsi_wilder(c: pd.Series, n: int) -> pd.Series:
    """RSI di Wilder: prima media semplice delle prime n variazioni, poi media_t = (media_{t-1}·(n−1) + x_t) / n."""
    d = c.diff().to_numpy()
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return pd.Series(out, index=c.index)
    su = np.where(d > 0, d, 0.0)
    giu = np.where(d < 0, -d, 0.0)
    ms, mg = su[1:n + 1].mean(), giu[1:n + 1].mean()
    for i in range(n, len(c)):
        if i > n:
            ms = (ms * (n - 1) + su[i]) / n
            mg = (mg * (n - 1) + giu[i]) / n
        out[i] = 100.0 if mg == 0 else 100 - 100 / (1 + ms / mg)
    return pd.Series(out, index=c.index)


def posizione_rsi(c: pd.Series, periodo: int, filtro: int, entrata: float, uscita: float) -> pd.Series:
    """Solo lato lungo: entra con RSI < entrata e chiusura sopra la media `filtro`, esce con RSI > uscita."""
    r = rsi_wilder(c, periodo).to_numpy()
    m = c.rolling(filtro).mean().to_numpy()
    p = c.to_numpy()
    out, dentro = np.full(len(c), np.nan), False
    for i in range(len(c)):
        if np.isnan(r[i]) or np.isnan(m[i]):
            continue
        if not dentro and r[i] < entrata and p[i] > m[i]:
            dentro = True
        elif dentro and r[i] > uscita:
            dentro = False
        out[i] = 1.0 if dentro else 0.0
    return pd.Series(out, index=c.index)


def posizione_sopra_media(c: pd.Series, finestra: int) -> pd.Series:
    m = c.rolling(finestra).mean()
    return (c > m).astype(float).where(m.notna())


def pesi_bassa_vol(c: pd.DataFrame, finestra: int, primi: int, ribilancio: int) -> pd.DataFrame:
    """Ogni `ribilancio` sedute (dalla prima con tutte le volatilità) pesi 1/primi sui meno volatili, poi fermi."""
    vol = c.pct_change(fill_method=None).rolling(finestra).std()
    pronti = vol.notna().all(axis=1).to_numpy()
    pesi = pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    primo = int(np.argmax(pronti)) if pronti.any() else len(c)
    attuali = None
    for i in range(primo, len(c)):
        if (i - primo) % ribilancio == 0:
            scelti = vol.iloc[i].sort_values(kind="stable").index[:primi]
            attuali = pd.Series(0.0, index=c.columns)
            attuali[scelti] = 1.0 / primi
        pesi.iloc[i] = attuali.to_numpy()
    return pesi


def pesi_momento(c: pd.DataFrame, finestra: int, salto: int, primi: int, ribilancio: int) -> pd.DataFrame:
    """Momento relativo: ogni `ribilancio` sedute pesi 1/primi sui migliori per c(t−salto)/c(t−finestra) − 1."""
    mom = c.shift(salto) / c.shift(finestra) - 1
    pronti = mom.notna().all(axis=1).to_numpy()
    pesi = pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    primo = int(np.argmax(pronti)) if pronti.any() else len(c)
    attuali = None
    for i in range(primo, len(c)):
        if (i - primo) % ribilancio == 0:
            scelti = mom.iloc[i].sort_values(ascending=False, kind="stable").index[:primi]
            attuali = pd.Series(0.0, index=c.columns)
            attuali[scelti] = 1.0 / primi
        pesi.iloc[i] = attuali.to_numpy()
    return pesi


def pesi(spec: Spec, c: pd.DataFrame, par: dict) -> pd.DataFrame:
    if spec.regola == "rsi":
        s = posizione_rsi(c.iloc[:, 0], par["periodo"], par["filtro"], par["entrata"], par["uscita"])
        return s.to_frame(c.columns[0])
    if spec.regola == "sopra_media":
        return posizione_sopra_media(c.iloc[:, 0], par["finestra"]).to_frame(c.columns[0])
    if spec.regola == "bassa_vol":
        return pesi_bassa_vol(c, par["finestra"], par["primi"], par["ribilancio"])
    if spec.regola == "momento":
        return pesi_momento(c, par["finestra"], par["salto"], par["primi"], par["ribilancio"])
    raise ValueError(spec.regola)


def rendimenti(spec: Spec, c: pd.DataFrame, par: dict) -> pd.Series:
    """Rendimenti netti giornalieri: pesi decisi alla chiusura di t-1, costi sul cambio dei pesi."""
    w = pesi(spec, c, par).shift(1)
    valide = w.notna().all(axis=1)
    w = w[valide]
    ret = c.pct_change(fill_method=None).reindex(w.index).fillna(0.0)
    lordi = (w * ret).sum(axis=1)
    giro = w.diff().abs().sum(axis=1)
    giro.iloc[0] = w.iloc[0].abs().sum()
    return lordi - giro * spec.costi_bps / 10_000


def rendimenti_apertura(spec: Spec, c: pd.DataFrame, o: pd.DataFrame, par: dict) -> pd.Series:
    """Come `rendimenti`, ma il segnale della chiusura di t si esegue all'apertura di t+1: la notte resta con i pesi
    vecchi, la seduta con i nuovi; costi sul cambio dei pesi, come alla chiusura."""
    w = pesi(spec, c, par)
    nuovi = w.shift(1)          # decisi alla chiusura di t-1, eseguiti all'apertura di t
    vecchi = w.shift(2)         # tenuti nella notte tra t-1 e t
    valide = nuovi.notna().all(axis=1)
    nuovi, vecchi = nuovi[valide], vecchi[valide].fillna(0.0)
    o = o.reindex(nuovi.index)
    cc = c.reindex(nuovi.index)
    notte = (o / c.shift(1).reindex(nuovi.index) - 1).fillna(0.0)
    giorno = (cc / o - 1).fillna(0.0)
    lordi = (vecchi * notte).sum(axis=1) + (nuovi * giorno).sum(axis=1)
    giro = nuovi.diff().abs().sum(axis=1)
    giro.iloc[0] = nuovi.iloc[0].abs().sum()
    return lordi - giro * spec.costi_bps / 10_000


def riassunto(r: pd.Series) -> dict:
    r = r.dropna()
    v = (1 + r).cumprod()
    anni = len(r) / ANNO
    return {"sharpe": sharpe(r), "rendimento_annuo": float(v.iloc[-1] ** (1 / anni) - 1) if anni > 0 else None,
            "max_drawdown": float((v / v.cummax() - 1).min()), "sedute": len(r)}


def confronta_entrata(spec: Spec, c: pd.DataFrame, o: pd.DataFrame, par: dict) -> dict:
    """Stessi parametri fissi su tutta la storia: entrata alla chiusura del segnale contro l'apertura dopo."""
    if spec.dal:
        c, o = c[c.index >= pd.Timestamp(spec.dal)], o[o.index >= pd.Timestamp(spec.dal)]
    # aperture mancanti o a zero (capita sugli ETF di Xetra in Yahoo): si usa la chiusura di ieri, niente salto notturno
    o = o.reindex(c.index).where(lambda x: x > 0).fillna(c.shift(1))
    ok = c.notna().all(axis=1) & o.notna().all(axis=1)
    c, o = c[ok], o[ok]
    chiusura = riassunto(rendimenti(spec, c, par))
    apertura = riassunto(rendimenti_apertura(spec, c, o, par))
    return {"scheda": spec.scheda, "parametri": par, "dal": str(c.index[0].date()), "chiusura": chiusura,
            "apertura": apertura, "scarto_sharpe": apertura["sharpe"] - chiusura["sharpe"]}


def buchi_recenti(c: pd.DataFrame, sedute: int = 10) -> dict:
    """Date delle ultime `sedute` in cui qualche simbolo non ha la chiusura mentre gli altri sì."""
    coda = c.iloc[-sedute:]
    out = {str(d.date()): [s for s in c.columns if pd.isna(riga[s])] for d, riga in coda.iterrows()
           if riga.isna().any() and riga.notna().any()}
    # giorni feriali senza nessuna chiusura (festivi compresi: da leggere col calendario della borsa)
    for d in pd.bdate_range(coda.index[0], coda.index[-1]).difference(coda.index):
        out[str(d.date())] = ["tutti"]
    return dict(sorted(out.items()))


ENTRATA = [
    (STRATEGIE[0], {"periodo": 2, "filtro": 200, "entrata": 10, "uscita": 70}),
    (STRATEGIE[1], {"finestra": 200}),
    (STRATEGIE[2], {"finestra": 126, "primi": 3, "ribilancio": 21}),
    (Spec("2026-12-13-settori-europa-momento", "momento",
          ["EXV1.DE", "EXV3.DE", "EXV4.DE", "EXV6.DE", "EXH1.DE", "EXH3.DE", "EXH4.DE", "EXH9.DE", "EXV2.DE",
           "EXV5.DE", "EXH5.DE", "EXH7.DE"], {}, {}, 15),
     {"finestra": 252, "salto": 21, "primi": 3, "ribilancio": 21}),
    (Spec("2026-12-20-settori-europa-bassa-volatilita", "bassa_vol",
          ["EXV1.DE", "EXV3.DE", "EXV4.DE", "EXV6.DE", "EXH1.DE", "EXH3.DE", "EXH4.DE", "EXH9.DE", "EXV2.DE",
           "EXV5.DE", "EXH5.DE", "EXH7.DE"], {}, {}, 15),
     {"finestra": 126, "primi": 3, "ribilancio": 21}),
]
FILE_ENTRATA = Path("dati/backtest/entrata_apertura.json")


# --- statistiche ------------------------------------------------------------------------------------------------

def sharpe(r: pd.Series) -> float:
    r = r.dropna()
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(ANNO)) if len(r) > 1 and sd > 0 else float("nan")


def sharpe_deflazionato(r: pd.Series, tentativi: int, sharpe_prove: list[float]) -> float:
    """Bailey e López de Prado (2014). Sharpe per seduta; SR0 = Sharpe massimo atteso tra `tentativi` prove nulle
    con la varianza degli Sharpe delle prove; curtosi non in eccesso."""
    r = r.dropna()
    t = len(r)
    if t < 3:
        return float("nan")
    sr = r.mean() / r.std(ddof=1)
    per_seduta = [x / math.sqrt(ANNO) for x in sharpe_prove if math.isfinite(x)]
    v = float(np.var(per_seduta, ddof=1)) if len(per_seduta) > 1 else 0.0
    nd = NormalDist()
    if tentativi > 1 and v > 0:
        sr0 = math.sqrt(v) * ((1 - EULERO) * nd.inv_cdf(1 - 1 / tentativi)
                              + EULERO * nd.inv_cdf(1 - 1 / (tentativi * math.e)))
    else:
        sr0 = 0.0
    g3 = float(((r - r.mean()) ** 3).mean() / r.std(ddof=0) ** 3)
    g4 = float(((r - r.mean()) ** 4).mean() / r.std(ddof=0) ** 4)
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2
    if den <= 0:
        return float("nan")
    return nd.cdf((sr - sr0) * math.sqrt(t - 1) / math.sqrt(den))


def walk_forward(spec: Spec, c: pd.DataFrame) -> tuple[pd.Series, list[dict]]:
    tagli = np.linspace(0, len(c), BLOCCHI + 1).astype(int)
    pezzi, scelte = [], []
    for k in range(1, BLOCCHI):
        passato = c.iloc[:tagli[k]]
        migliore = max(spec.combinazioni(), key=lambda p: np.nan_to_num(sharpe(rendimenti(spec, passato, p)), nan=-9))
        r = rendimenti(spec, c.iloc[:tagli[k + 1]], migliore)
        inizio = c.index[tagli[k]]
        pezzi.append(r[r.index >= inizio])
        scelte.append({"blocco": k, "dal": str(inizio.date()), "parametri": migliore})
    return pd.concat(pezzi), scelte


def esamina(spec: Spec, c: pd.DataFrame, tentativi_desk: int | None = None) -> dict:
    if spec.dal:
        c = c[c.index >= pd.Timestamp(spec.dal)]
    c = c.dropna(how="any")
    oos, scelte = walk_forward(spec, c)
    prove = [sharpe(rendimenti(spec, c, p)) for p in spec.combinazioni()]
    n = len(spec.combinazioni())
    out = {"scheda": spec.scheda, "simboli": spec.simboli, "dal": str(oos.index[0].date()),
           "al": str(oos.index[-1].date()), "sedute": len(oos), "sharpe": sharpe(oos),
           "sharpe_deflazionato": sharpe_deflazionato(oos, n, prove), "tentativi": n, "scelte": scelte,
           "sharpe_prove": dict(zip([json.dumps(p, sort_keys=True) for p in spec.combinazioni()], prove))}
    if tentativi_desk:
        out["sharpe_deflazionato_desk"] = sharpe_deflazionato(oos, tentativi_desk, prove)
        out["tentativi_desk"] = tentativi_desk
    return out


# --- confronto con il motore ------------------------------------------------------------------------------------

def confronta(nostro: dict, motore: dict) -> dict:
    """Scarti tra il ricalcolo e il JSON del motore; `scarto_grande` se uno supera SOGLIA_SCARTO."""
    fc = motore.get("fuori_campione", {})
    voci = {"sharpe": (nostro["sharpe"], fc.get("sharpe")),
            "sharpe_deflazionato": (nostro["sharpe_deflazionato"], motore.get("sharpe_deflazionato"))}
    righe = {}
    for k, (a, b) in voci.items():
        d = None if a is None or b is None or not (math.isfinite(a) and math.isfinite(b)) else a - b
        righe[k] = {"ricalcolo": a, "motore": b, "scarto": d}
    scelte_m = [s.get("parametri") for s in motore.get("scelte_walk_forward", [])]
    scelte_n = [s["parametri"] for s in nostro["scelte"]]
    return {"scheda": nostro["scheda"], "voci": righe,
            "stesse_scelte": scelte_m == scelte_n, "scelte_motore": scelte_m, "scelte_ricalcolo": scelte_n,
            "periodo_motore": [fc.get("dal"), fc.get("al")], "periodo_ricalcolo": [nostro["dal"], nostro["al"]],
            "scarto_grande": any(r["scarto"] is not None and abs(r["scarto"]) > SOGLIA_SCARTO
                                 for r in righe.values())}


def tentativi_del_desk(cartella: Path = Path("dati/backtest")) -> int | None:
    p = cartella / "registro_varianti.json"
    if not p.exists():
        return None
    totale = json.loads(p.read_text()).get("totale")
    return int(totale) if totale else None


def scarica(simboli: list[str], colonna: str = "Close") -> pd.DataFrame:  # pragma: no cover - rete, Actions
    import yfinance as yf

    colonne = {}
    for s in simboli:
        df = yf.download(s, period="max", auto_adjust=True, progress=False)
        c = df[colonna]
        if isinstance(c, pd.DataFrame):
            c = c.iloc[:, 0]
        c.index = pd.to_datetime(c.index).tz_localize(None)
        colonne[s] = c.dropna()
    return pd.DataFrame(colonne)


def esegui(cartella: Path = Path(".")) -> dict:  # pragma: no cover - rete
    n_desk = tentativi_del_desk(cartella / "dati/backtest")
    risultati, confronti = [], []
    for spec in STRATEGIE:
        nostro = esamina(spec, scarica(spec.simboli), n_desk)
        risultati.append(nostro)
        pm = cartella / "dati/backtest" / f"{spec.scheda}.json"
        if pm.exists():
            confronti.append(confronta(nostro, json.loads(pm.read_text())))
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "soglia_scarto": SOGLIA_SCARTO,
           "ricalcoli": risultati, "confronti": confronti}
    (cartella / FILE).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


def esegui_entrata(cartella: Path = Path(".")) -> dict:  # pragma: no cover - rete
    righe, buchi, aperture_sostituite = [], {}, {}
    for spec, par in ENTRATA:
        c, o = scarica(spec.simboli), scarica(spec.simboli, "Open")
        aperture_sostituite[spec.scheda] = int(((o <= 0) | o.isna()).where(c.notna()).sum().sum())
        righe.append(confronta_entrata(spec, c, o, par))
        buchi[spec.scheda] = buchi_recenti(c)
    out = {"generato": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "confronti": righe,
           "buchi_recenti": buchi,
           "aperture_sostituite": aperture_sostituite}
    (cartella / FILE_ENTRATA).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float))
    return out


if __name__ == "__main__":  # pragma: no cover
    if "--entrata" in sys.argv:
        for x in esegui_entrata()["confronti"]:
            print(x["scheda"], round(x["chiusura"]["sharpe"], 2), "→", round(x["apertura"]["sharpe"], 2))
        sys.exit(0)
    r = esegui()
    for c in r["confronti"]:
        v = c["voci"]
        print(c["scheda"], {k: (round(x["ricalcolo"], 3), x["motore"] and round(x["motore"], 3)) for k, x in v.items()},
              "stesse scelte" if c["stesse_scelte"] else "scelte diverse", "SCARTO" if c["scarto_grande"] else "ok")
