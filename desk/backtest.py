"""Motore di backtest del desk (B-004, fase 1: barre giornaliere).

Una strategia è un file Markdown in `idee/strategie/` con un blocco ```backtest``` in YAML:

    ticker: SPY
    regola: incrocio_medie          # vedi REGOLE
    parametri: {veloce: 50, lenta: 200}
    prove:                          # facoltativo: griglia per la walk-forward (ogni combinazione è un tentativo)
      veloce: [20, 50]
      lenta: [100, 200]
    direzione: long                 # long | long_short
    costi_bps: 10                   # costo per ogni cambio di posizione, andata o ritorno, in punti base
    liquidita: fred:DTB3            # facoltativo, T-bill USA a 3 mesi sul capitale libero
    dal: 2005-01-01

Regole fisse e senza look-ahead: il segnale si calcola sulla chiusura del giorno t e la posizione vale dal giorno
t+1. Il tasso privo di rischio predefinito è zero. Le metriche seguono il laboratorio di edge-desk
(`edgedesk/lab/metrics.py`): Sharpe probabilistico e deflazionato di Bailey e López de Prado, con il numero di
tentativi uguale alle combinazioni provate. Nessun codice arbitrario: solo le regole di REGOLE.
"""

from __future__ import annotations

import itertools
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import yaml

from . import liquidita

GIORNI_ANNO = liquidita.GIORNI_ANNO
EULER_GAMMA = 0.5772156649
_N = NormalDist()

# Soglie del verdetto (docs/CALENDARIO.md, percorso dell'algotrading)
ANNI_MINIMI = 3
TRADE_MINIMI = 30
SHARPE_OOS_MINIMO = 0.5
DSR_MINIMO = 0.95
FOLD = 5
ANNI_MINIMI_ORA = 1.5  # con le barre orarie lo storico gratuito arriva a circa 2 anni
MARGINE_SHARPE = 0.1

# B-017. La classificazione del cockpit incorpora l'isteresi. Il punteggio da solo non basta.
REGIMI = ("rialzo", "neutro", "stress")
GRUPPO_REGIME = {"RISK-ON PIENO": "rialzo", "COSTRUTTIVO": "rialzo", "NEUTRALE / LATERALE": "neutro",
                 "DIFENSIVO": "stress", "STRESS / RISK-OFF": "stress"}
SEDUTE_MINIME_REGIME = 60


# ---------------------------------------------------------------- regole

def _sma(c: pd.Series, n: int) -> pd.Series:
    return c.rolling(n, min_periods=n).mean()


def _rsi(c: pd.Series, n: int) -> pd.Series:
    d = c.diff()
    su = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    giu = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = su / giu.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).where(giu != 0, 100.0)


def incrocio_medie(c: pd.Series, veloce: int = 50, lenta: int = 200) -> pd.Series:
    """+1 quando la media veloce è sopra la lenta, -1 sotto."""
    if veloce >= lenta:
        raise ValueError("La media veloce deve essere più corta della lenta")
    v, l_ = _sma(c, veloce), _sma(c, lenta)
    return pd.Series(np.where(v > l_, 1.0, -1.0), index=c.index).where(l_.notna())


def sopra_media(c: pd.Series, finestra: int = 200, riferimento: pd.Series | None = None) -> pd.Series:
    """+1 quando la chiusura è sopra la sua media a `finestra` sedute, -1 sotto (B-022). Con `riferimento` il filtro
    guarda un altro titolo (es. TQQQ comprato quando QQQ è sopra la sua media): la serie è allineata alle date del
    titolo negoziato, con l'ultimo valore noto."""
    base = c if riferimento is None else riferimento.reindex(c.index.union(riferimento.index)).sort_index().ffill() \
        .reindex(c.index)
    m = _sma(base, finestra)
    return pd.Series(np.where(base > m, 1.0, -1.0), index=c.index).where(m.notna() & base.notna())


def rsi_ritorno(c: pd.Series, periodo: int = 2, entrata: float = 10, uscita: float = 70,
                filtro: int = 200) -> pd.Series:
    """Ritorno alla media: compra quando l'RSI scende sotto `entrata` sopra la media `filtro`, esce sopra `uscita`.
    Lato corto speculare (RSI sopra 100-entrata, sotto la media)."""
    r, m = _rsi(c, periodo), _sma(c, filtro)
    stato, fuori = 0.0, []
    for x, p, mm in zip(r, c, m):
        if math.isnan(x) or math.isnan(mm):
            fuori.append(np.nan)
            continue
        if stato == 0:
            if x < entrata and p > mm:
                stato = 1.0
            elif x > 100 - entrata and p < mm:
                stato = -1.0
        elif stato == 1 and x > uscita:
            stato = 0.0
        elif stato == -1 and x < 100 - uscita:
            stato = 0.0
        fuori.append(stato)
    return pd.Series(fuori, index=c.index)


def rottura(c: pd.Series, entrata: int = 55, uscita: int = 20) -> pd.Series:
    """Rottura di Donchian sulle chiusure: lungo sopra il massimo di `entrata` giorni, chiude sotto il minimo di
    `uscita`; corto speculare."""
    hi, lo = c.shift(1).rolling(entrata).max(), c.shift(1).rolling(entrata).min()
    hi_u, lo_u = c.shift(1).rolling(uscita).max(), c.shift(1).rolling(uscita).min()
    stato, fuori = 0.0, []
    for p, a, b, au, bu in zip(c, hi, lo, hi_u, lo_u):
        if math.isnan(a):
            fuori.append(np.nan)
            continue
        if p > a:
            stato = 1.0
        elif p < b:
            stato = -1.0
        elif stato == 1 and p < bu:
            stato = 0.0
        elif stato == -1 and p > au:
            stato = 0.0
        fuori.append(stato)
    return pd.Series(fuori, index=c.index)


def momento(c: pd.Series, finestra: int = 252, salto: int = 21) -> pd.Series:
    """Momento assoluto (time-series): segno del rendimento da t-finestra a t-salto."""
    r = c.shift(salto) / c.shift(finestra) - 1
    return np.sign(r).where(r.notna())


def compra_e_tieni(c: pd.Series) -> pd.Series:
    return pd.Series(1.0, index=c.index)


def gap_ritorno(c: pd.Series, soglia: float = 0.5) -> pd.Series:
    """Ritorno del gap d'apertura, solo con `barre: ora`: se la prima barra del giorno chiude oltre `soglia`% sotto
    la chiusura del giorno prima si compra (sopra: si vende), dalla barra dopo fino alla chiusura del giorno; la notte
    sempre fuori. Il segnale si conosce alla chiusura della prima barra, la posizione parte dalla barra dopo."""
    idx = pd.DatetimeIndex(c.index)
    if len(idx) and (idx.normalize() == idx).all():
        raise ValueError("gap_ritorno: serve `barre: ora`")
    giorno = pd.Series(idx.normalize(), index=c.index)
    nuovo = giorno.ne(giorno.shift(1))
    ultima = giorno.ne(giorno.shift(-1))
    chiusura_prima = c.shift(1).where(nuovo)  # ultima chiusura del giorno prima, sulla prima barra
    gap = (c / chiusura_prima - 1).where(nuovo).groupby(giorno).transform("first") * 100
    segnale = pd.Series(0.0, index=c.index)
    segnale[gap <= -soglia] = 1.0
    segnale[gap >= soglia] = -1.0
    segnale[ultima] = 0.0  # niente notte: la barra finale chiude la posizione
    return segnale


REGOLE = {"incrocio_medie": incrocio_medie, "sopra_media": sopra_media, "gap_ritorno": gap_ritorno, "rsi_ritorno": rsi_ritorno, "rottura": rottura,
          "momento": momento, "compra_e_tieni": compra_e_tieni}


# ---------------------------------------------------------------- strategia

@dataclass
class Strategia:
    ticker: str
    regola: str
    parametri: dict = field(default_factory=dict)
    prove: dict = field(default_factory=dict)
    direzione: str = "long"
    costi_bps: float = 10.0
    dal: date | None = None
    esecuzione: str = "chiusura"  # chiusura (ordine a fine seduta, MOC) | apertura (seduta dopo il segnale)
    barre: str = "giorno"  # giorno | ora (Yahoo gratis: solo gli ultimi 730 giorni, verdetto al massimo DA RIVEDERE)
    aperture: pd.Series | None = field(default=None, repr=False)  # prezzi di apertura, li carica la CLI
    segnale: str | None = None  # titolo da cui la regola sopra_media legge il filtro (B-022)
    serie_segnale: pd.Series | None = field(default=None, repr=False)  # chiusure di `segnale`, le carica la CLI
    stop_pct: float | None = None  # B-006b: stop in perdita sulle chiusure, in % dal prezzo d'entrata
    sedute_max: int | None = None  # B-006b: uscita a tempo dopo N sedute in posizione
    liquidita: str | None = None
    serie_liquidita: pd.Series | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        liquidita.valida(self.liquidita)
        if self.esecuzione not in ("chiusura", "apertura"):
            raise ValueError("esecuzione: chiusura oppure apertura")
        if self.barre not in ("giorno", "ora"):
            raise ValueError("barre: giorno oppure ora")
        if self.barre == "ora" and self.esecuzione == "apertura":
            raise ValueError("con le barre orarie l'esecuzione è sempre alla chiusura della barra")
        if self.regola not in REGOLE:
            raise ValueError(f"Regola sconosciuta: {self.regola}. Disponibili: {', '.join(REGOLE)}")
        if self.direzione not in ("long", "long_short"):
            raise ValueError("direzione: long oppure long_short")
        if not (0 <= float(self.costi_bps) < 1000):
            raise ValueError("costi_bps non valido")
        if self.stop_pct is not None and not (0 < float(self.stop_pct) < 100):
            raise ValueError("stop_pct: tra 0 e 100")
        if self.sedute_max is not None and int(self.sedute_max) < 1:
            raise ValueError("sedute_max: almeno 1")
        if self.segnale and self.regola != "sopra_media":
            raise ValueError("segnale da altro titolo: solo con la regola sopra_media")

    def combinazioni(self) -> list[dict]:
        if not self.prove:
            return [dict(self.parametri)]
        chiavi = list(self.prove)
        return [{**self.parametri, **dict(zip(chiavi, v))} for v in itertools.product(*self.prove.values())]


BLOCCO = re.compile(r"```backtest\s*\n(.*?)```", re.S)


def leggi_strategia(testo: str):
    """Strategia su un titolo (`ticker:`) o su un portafoglio (`universo:`, vedi desk/portafogli.py)."""
    m = BLOCCO.search(testo)
    if not m:
        raise ValueError("Manca il blocco ```backtest``` nel file della strategia")
    dati = yaml.safe_load(m.group(1)) or {}
    if "universo" in dati:
        from .portafogli import StrategiaMulti

        return StrategiaMulti.da_blocco(dati)
    if "componenti" in dati:
        from .combinata import StrategiaCombinata

        return StrategiaCombinata.da_blocco(dati)
    ammessi = {"ticker", "regola", "parametri", "prove", "direzione", "costi_bps", "dal", "esecuzione", "barre",
               "segnale", "stop_pct", "sedute_max", "liquidita"}
    extra = set(dati) - ammessi
    if extra:
        raise ValueError(f"Campi non ammessi nel blocco backtest: {', '.join(sorted(extra))}")
    if not dati.get("ticker") or not dati.get("regola"):
        raise ValueError("Servono almeno ticker e regola")
    return Strategia(**dati)


# ---------------------------------------------------------------- motore e metriche

def normalizza_parametri(regola: str, parametri: dict) -> dict:
    """Nomi vecchi dei parametri ancora fissati nel registro del paper trading. Chi rinomina un parametro aggiunge qui
    la traduzione: `tests/test_registro_paper.py` blocca le rinomine che romperebbero il registro."""
    if regola == "sopra_media" and "lenta" in parametri:
        # fissati prima di B-022 (incrocio_medie con veloce 1): stessa regola
        return {k: v for k, v in parametri.items() if k not in ("veloce", "lenta")} | {"finestra": parametri["lenta"]}
    return parametri


def segnale_regola(c: pd.Series, s: Strategia, parametri: dict) -> pd.Series:
    """Segnale grezzo della regola; con `segnale` (B-022) il filtro legge le chiusure dell'altro titolo."""
    parametri = normalizza_parametri(s.regola, parametri)
    if getattr(s, "segnale", None):
        if s.serie_segnale is None:
            raise ValueError(f"la strategia filtra su {s.segnale}: servono le sue chiusure")
        parametri = {**parametri, "riferimento": s.serie_segnale}
    return REGOLE[s.regola](c, **parametri)


def applica_uscite(segnale: pd.Series, c: pd.Series, stop_pct: float | None = None,
                   sedute_max: int | None = None) -> pd.Series:
    """Stop e uscite a tempo (B-006b) sul segnale di chiusura. Un trade parte quando il segnale cambia verso (entrata
    alla chiusura di quel giorno); esce alla prima chiusura con perdita ≥ `stop_pct`% dall'entrata o dopo `sedute_max`
    sedute, e non rientra finché il segnale della regola non si azzera o gira. Stop sulle chiusure: con barre
    giornaliere il minimo della seduta non si usa (vedi desk/simulati.py per gli stop sul minimo e massimo)."""
    if stop_pct is None and sedute_max is None:
        return segnale
    out = segnale.astype(float).copy()
    verso, entrata, sedute, fermo = 0.0, None, 0, False
    for i, (s_i, prezzo) in enumerate(zip(segnale.to_numpy(dtype=float), c.to_numpy(dtype=float))):
        v = 0.0 if not np.isfinite(s_i) else float(np.sign(s_i))
        if v != verso:  # trade nuovo (o uscita della regola)
            verso, entrata, sedute, fermo = v, prezzo, 0, False
            continue
        if v == 0 or fermo:
            out.iloc[i] = 0.0 if fermo else out.iloc[i]
            continue
        sedute += 1
        perdita = -v * (prezzo / entrata - 1) * 100 if entrata else 0.0
        if (stop_pct is not None and perdita >= float(stop_pct)) or (sedute_max is not None
                                                                       and sedute >= int(sedute_max)):
            fermo = True
            out.iloc[i] = 0.0
    return out


def rendimenti(c: pd.Series, s: Strategia, parametri: dict) -> tuple[pd.Series, pd.Series]:
    """(rendimenti giornalieri netti, posizione tenuta). Posizione di t = segnale della chiusura di t-1."""
    segnale = segnale_regola(c, s, parametri)
    if s.direzione == "long":
        segnale = segnale.clip(lower=0)
    segnale = applica_uscite(segnale, c, getattr(s, "stop_pct", None), getattr(s, "sedute_max", None))
    pos = segnale.shift(1)
    cambi = pos.fillna(0).diff().abs().fillna(pos.fillna(0).abs())
    if s.esecuzione == "apertura":
        # il segnale della chiusura di t si esegue all'apertura di t+1: la notte tra t e t+1 resta con la
        # posizione vecchia, la seduta di t+1 con la nuova
        if s.aperture is None:
            raise ValueError("esecuzione all'apertura: servono i prezzi di apertura")
        o = s.aperture.reindex(c.index).astype(float)
        notte, giorno = o / c.shift(1) - 1, c / o - 1
        lordi = pos.shift(1).fillna(0) * notte + pos * giorno
        valide = pos.notna() & notte.notna() & giorno.notna()
    else:
        ret = c.pct_change()
        lordi = pos * ret
        valide = pos.notna() & ret.notna()
    if s.liquidita:
        # Con esecuzione all'apertura la notte è ancora della posizione precedente.
        impegnata = pos.shift(1).fillna(0) if s.esecuzione == "apertura" else pos
        lordi += (1 - impegnata.abs()).clip(lower=0) * liquidita.tassi(s, c.index)
    netti = lordi - cambi * float(s.costi_bps) / 10_000
    return netti[valide], pos[valide]


def sharpe(r: pd.Series) -> float:
    r = r.dropna()
    sd = r.std(ddof=1) if len(r) > 1 else float("nan")
    return float(r.mean() / sd * math.sqrt(GIORNI_ANNO)) if sd and math.isfinite(sd) and sd > 0 else float("nan")


def max_drawdown(r: pd.Series) -> float:
    v = np.concatenate([[1.0], np.cumprod(1 + r.dropna().to_numpy())])
    return float(np.min(v / np.maximum.accumulate(v) - 1))


def rendimento_annuo(r: pd.Series) -> float:
    r = r.dropna()
    return float(np.prod(1 + r.to_numpy()) ** (GIORNI_ANNO / len(r)) - 1) if len(r) else float("nan")


def sharpe_probabilistico(sr: float, n: int, asimmetria: float, curtosi: float, sr0: float = 0.0) -> float:
    """Bailey e López de Prado (2012). sr e sr0 per periodo (non annualizzati); curtosi non in eccesso."""
    den = 1 - asimmetria * sr + (curtosi - 1) / 4 * sr ** 2
    if n < 2 or den <= 0 or not math.isfinite(sr):
        return float("nan")
    return _N.cdf((sr - sr0) * math.sqrt(n - 1) / math.sqrt(den))


def sharpe_massimo_atteso(tentativi: int, varianza_sr: float) -> float:
    if tentativi <= 1:
        return 0.0
    return math.sqrt(varianza_sr) * ((1 - EULER_GAMMA) * _N.inv_cdf(1 - 1 / tentativi)
                                     + EULER_GAMMA * _N.inv_cdf(1 - 1 / (tentativi * math.e)))


def sharpe_deflazionato(r: pd.Series, tentativi: int, sharpe_tentativi: list[float]) -> float:
    r = r.dropna()
    if len(r) < 3:
        return float("nan")
    sd = r.std(ddof=1)
    sr = float(r.mean() / sd) if sd > 0 else float("nan")
    validi = [x / math.sqrt(GIORNI_ANNO) for x in sharpe_tentativi if math.isfinite(x)]
    var = float(np.var(validi, ddof=1)) if len(validi) > 1 else 0.0
    return sharpe_probabilistico(sr, len(r), float(r.skew()), float(r.kurt() + 3),
                                 sr0=sharpe_massimo_atteso(tentativi, var))


def _trade(pos: pd.Series) -> int:
    p = pos.fillna(0)
    return int(((p != p.shift(1)) & (p != 0)).sum())


def riassunto(r: pd.Series, pos: pd.Series, tasso: pd.Series | None = None) -> dict:
    return {"rendimento_annuo": rendimento_annuo(r), "volatilita_annua": float(r.std(ddof=1) * math.sqrt(GIORNI_ANNO)),
            "sharpe": sharpe(liquidita.eccesso(r, tasso)), "max_drawdown": max_drawdown(r), "trade": _trade(pos),
            "esposizione": float((pos.fillna(0) != 0).mean()), "giorni": int(len(r)),
            "dal": str(r.index[0].date() if hasattr(r.index[0], "date") else r.index[0]) if len(r) else None,
            "al": str(r.index[-1].date() if hasattr(r.index[-1], "date") else r.index[-1]) if len(r) else None}


def esposizione_media(pos: pd.Series) -> float:
    """Quota media del capitale in posizione, lunga o corta (|posizione|), sulle barre fuori campione."""
    return float(pos.fillna(0).abs().mean()) if len(pos) else 0.0


def pari_esposizione(r_bh: pd.Series, quota: float, tasso: pd.Series | None = None) -> dict:
    """Confronto diagnostico della fucina del 16/12. Non entra in `giudica`."""
    r = r_bh * quota
    if tasso is not None:
        r += max(0, 1 - quota) * tasso.reindex(r.index)
    return {**riassunto(r, pd.Series(quota, index=r.index), tasso), "quota": quota}


def avviso_indice(oos: dict, *confronti: tuple[str, dict | None]) -> str | None:
    """CEO 22/12: per la promozione conta anche l'indice tenuto alla stessa esposizione media. È un avviso: non
    cambia il verdetto e non boccia da solo le promosse. Scatta se lo Sharpe fuori campione è sotto quello di un
    confronto a pari esposizione."""
    sotto = [f"{nome} (Sharpe {_f(c['sharpe'])} contro {_f(oos['sharpe'])})" for nome, c in confronti
             if c and np.isfinite(c.get("sharpe", np.nan)) and np.isfinite(oos.get("sharpe", np.nan))
             and oos["sharpe"] < c["sharpe"]]
    if not sotto:
        return None
    return "non batte l'indice tenuto alla stessa esposizione media: " + "; ".join(sotto)


def walk_forward(c: pd.Series, s: Strategia, fold: int = FOLD) -> tuple[pd.Series, pd.Series, list[dict]]:
    """Walk-forward ancorata: per ogni blocco dal secondo, sceglie i parametri con lo Sharpe migliore su tutto il
    passato e li applica al blocco. Restituisce i rendimenti fuori campione concatenati."""
    combinazioni = s.combinazioni()
    tasso = liquidita.tassi(s, c.index)
    tagli = np.linspace(0, len(c), fold + 1, dtype=int)
    pezzi_r, pezzi_p, scelte = [], [], []
    for k in range(1, fold):
        passato = c.iloc[:tagli[k]]
        migliore = max(combinazioni, key=lambda p: np.nan_to_num(
            sharpe(per_sharpe(rendimenti(passato, s, p)[0], tasso)), nan=-np.inf if tasso is not None else -9))
        # il blocco si calcola su tutta la storia fino alla sua fine, così le medie lunghe sono già pronte
        r, pos = rendimenti(c.iloc[:tagli[k + 1]], s, migliore)
        inizio = c.index[tagli[k]]
        pezzi_r.append(r[r.index >= inizio])
        pezzi_p.append(pos[pos.index >= inizio])
        scelte.append({"blocco": k, "dal": str(inizio.date() if hasattr(inizio, "date") else inizio),
                       "parametri": migliore, "sharpe_blocco": sharpe(per_sharpe(pezzi_r[-1], tasso))})
    return pd.concat(pezzi_r), pd.concat(pezzi_p), scelte


def giudica(oos: dict, dsr: float, confronto: dict) -> tuple[str, str]:
    """Verdetto e motivo con le soglie del desk (stesse per un titolo e per i portafogli)."""
    motivi = []
    if oos["trade"] < TRADE_MINIMI:
        motivi.append(f"solo {oos['trade']} trade fuori campione (minimo {TRADE_MINIMI})")
    if not (oos["sharpe"] >= SHARPE_OOS_MINIMO):
        motivi.append(f"Sharpe fuori campione {_f(oos['sharpe'])} sotto {_f(SHARPE_OOS_MINIMO)}")
    if not (dsr >= DSR_MINIMO):
        motivi.append(f"Sharpe deflazionato {_f(dsr)} sotto {_f(DSR_MINIMO)} (può essere fortuna)")
    # PM 13/12: Sharpe almeno quello del confronto meno 0,1 E drawdown migliore (prima bastava uno dei due)
    if not (oos["sharpe"] >= confronto["sharpe"] - MARGINE_SHARPE):
        motivi.append(f"Sharpe {_f(oos['sharpe'])} sotto quello del confronto ({_f(confronto['sharpe'])}) "
                      f"meno {_f(MARGINE_SHARPE)}")
    if not (oos["max_drawdown"] > confronto["max_drawdown"]):
        motivi.append("drawdown non migliore del confronto")
    if not motivi:
        verdetto = "PROMOSSA"
    elif oos["sharpe"] > 0 and len(motivi) <= 2:
        verdetto = "DA RIVEDERE"
    else:
        verdetto = "BOCCIATA"
    return verdetto, "; ".join(motivi) or "supera tutte le soglie"


def giornaliero(r: pd.Series) -> pd.Series:
    """Rendimenti di barre infragiornaliere composti per giorno."""
    return (1 + r).groupby(r.index.normalize()).prod() - 1


def per_sharpe(r: pd.Series, tasso: pd.Series | None) -> pd.Series:
    """Con DTB3 lo Sharpe usa gli eccessi per seduta, anche nella scelta dei parametri."""
    if tasso is not None and not r.index.equals(r.index.normalize()):
        tasso = liquidita.giornalieri(tasso, r.index)
        r = giornaliero(r)
    return liquidita.eccesso(r, tasso)


@dataclass(frozen=True)
class StoricoRegimi:
    ultimo_dato: date
    settimane: dict[date, str]
    sedute: dict[date, str] | None = None


def _settimane(storia: list, ultimo: date) -> dict[date, str]:
    gruppi = {}
    for riga in storia:
        try:
            venerdi = date.fromisoformat(riga["d"])
            gruppo = GRUPPO_REGIME.get(riga["st"])
        except (ValueError, KeyError, TypeError):
            continue
        # W-FRI può già etichettare con una data futura la settimana in corso.
        if venerdi.weekday() == 4 and venerdi <= ultimo:
            if venerdi in gruppi and gruppi[venerdi] != gruppo:
                gruppo = None  # etichette contraddittorie
            gruppi[venerdi] = gruppo
    return {d: g for d, g in gruppi.items() if g}


def _osservati(archivio: Path) -> StoricoRegimi | None:
    """Ultimo venerdì chiuso, come risultava quel mattino prima delle 09:00 di Roma."""
    sedute = {}
    roma = ZoneInfo("Europe/Rome")
    for file in archivio.glob("*.json"):
        try:
            giorno = date.fromisoformat(file.stem)
            copia = json.loads(file.read_bytes())
            ora = datetime.fromisoformat(copia["ricevuto_utc"])
            if ora.tzinfo is None or ora.astimezone(roma).date() != giorno:
                continue
            if ora >= datetime.combine(giorno, time(9), roma):
                continue
            payload = copia["payload"]
            ultimo = date.fromisoformat(payload["meta"]["ultimo_dato"])
            if ultimo > giorno:
                continue
            venerdi = giorno - timedelta(days=(giorno.weekday() - 4) % 7 or 7)
            gruppo = _settimane(payload["storia"], ultimo).get(venerdi)
            if gruppo:
                sedute[giorno] = gruppo
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return StoricoRegimi(max(sedute), {}, sedute) if sedute else None


def carica_regimi(cartella_dati: Path, *, scarica: bool = False) -> StoricoRegimi | None:
    """Con archivio attivo, mai completare i buchi con la storia rivista."""
    from . import fonti_esterne as fonti

    archivio = cartella_dati / "regimi"
    if archivio.is_dir():
        return _osservati(archivio)
    locale = cartella_dati / "cruscotto" / "cockpit.json"
    for rete in ([True, False] if scarica else [False]):
        try:
            dati = json.loads(fonti._scarica(fonti.COCKPIT, 2_000_000) if rete else locale.read_bytes())
            ultimo = date.fromisoformat(dati["meta"]["ultimo_dato"])
            settimane = _settimane(dati["storia"], ultimo)
            if settimane:
                return StoricoRegimi(ultimo, settimane)
        except fonti._ERRORI:
            continue
    return None


def _sharpe_regime(r: pd.Series) -> float | None:
    # Una serie costante può dare una volatilità infinitesima per arrotondamento.
    if r.nunique() < 2:
        return None
    valore = sharpe(r)
    return valore if math.isfinite(valore) else None


def per_regime(r: pd.Series, confronto: pd.Series, regimi: StoricoRegimi | None,
               tasso: pd.Series | None = None) -> dict:
    """Diagnosi sui rendimenti giornalieri netti già fuori campione, a parità di date col confronto.

    L'ultimo venerdì strettamente precedente vale per una sola settimana. Nessun riempimento dei buchi.
    Le sedute di uno stato possono essere disgiunte, quindi non ricostruiamo trade, drawdown o promozioni.
    """
    dati = pd.DataFrame({"strategia": r, "confronto": confronto.reindex(r.index)})
    dati = dati.replace([np.inf, -np.inf], np.nan).dropna()
    venerdi = (dati.index - pd.offsets.Week(weekday=4)).date
    osservati = regimi is not None and regimi.sedute is not None
    if osservati:
        dati["regime"] = [regimi.sedute.get(d) for d in dati.index.date]
    else:
        dati["regime"] = [regimi.settimane.get(d) if regimi else None for d in venerdi]
    gruppi = {}
    for nome in REGIMI:
        campione = dati[dati["regime"] == nome]
        n = len(campione)
        sr = _sharpe_regime(liquidita.eccesso(campione["strategia"], tasso))
        rif = _sharpe_regime(liquidita.eccesso(campione["confronto"], tasso))
        if n < SEDUTE_MINIME_REGIME or sr is None or rif is None:
            esito = "n.d."
        elif sr >= SHARPE_OOS_MINIMO and sr >= rif - MARGINE_SHARPE:
            esito = "favorevole"
        else:
            esito = "debole"
        gruppi[nome] = {"giorni": n, "esito": esito,
                        "media_bps": float(campione["strategia"].mean() * 10_000) if n else None,
                        "sharpe": sr, "sharpe_confronto": rif}
    buoni = [k for k, v in gruppi.items() if v["esito"] == "favorevole"]
    completi = all(v["esito"] != "n.d." for v in gruppi.values())
    return {"ultimo_dato": regimi.ultimo_dato.isoformat() if regimi else None, "gruppi": gruppi,
            "osservati": osservati,
            "non_classificati": len(r) - sum(v["giorni"] for v in gruppi.values()),
            "favorevole_solo_in": buoni[0] if completi and len(buoni) == 1 else None}


def curva_settimanale(r: pd.Series, confronto: pd.Series) -> dict:
    """Equity fuori campione (base 1) di strategia e confronto, un punto a settimana, per i grafici del cruscotto."""
    eq = pd.concat({"strategia": (1 + r).cumprod(), "confronto": (1 + confronto.reindex(r.index).fillna(0)).cumprod()},
                   axis=1).resample("W-FRI").last().dropna()
    return {"date": [str(d.date()) for d in eq.index], "strategia": [round(float(x), 4) for x in eq["strategia"]],
            "confronto": [round(float(x), 4) for x in eq["confronto"]]}


def per_combinazione(combinazioni: list[dict], sharpe_tutti: list[float]) -> list[dict]:
    return [{"parametri": p, "sharpe": s} for p, s in zip(combinazioni, sharpe_tutti)]


def esamina(c: pd.Series, s: Strategia, *, regimi: StoricoRegimi | None = None) -> dict:
    c = c.dropna().astype(float)
    if s.dal:
        c = c[c.index >= pd.Timestamp(s.dal)]
    orarie = getattr(s, "barre", "giorno") == "ora"
    anni = (c.index.normalize().nunique() if orarie else len(c)) / GIORNI_ANNO
    minimo = ANNI_MINIMI_ORA if orarie else ANNI_MINIMI
    base = {"ticker": s.ticker, "regola": s.regola, "direzione": s.direzione, "costi_bps": s.costi_bps,
            "esecuzione": s.esecuzione, "barre": s.barre, "tasso_privo_di_rischio": s.liquidita or "zero (dichiarato)",
            "anni_di_storia": round(anni, 1),
            "tentativi": len(s.combinazioni())}
    if anni < minimo:
        return {**base, "verdetto": "DATI INSUFFICIENTI",
                "motivo": f"servono almeno {minimo:g} anni di storia, ce ne sono {anni:.1f}".replace(".", ",")}
    tutti = {json.dumps(p, sort_keys=True): rendimenti(c, s, p) for p in s.combinazioni()}
    tasso = liquidita.tassi(s, c.index)
    sharpe_tutti = [sharpe(per_sharpe(r, tasso)) for r, _ in tutti.values()]
    r_wf, p_wf, scelte = walk_forward(c, s)
    r_bh, _ = rendimenti(c, Strategia(s.ticker, "compra_e_tieni", costi_bps=s.costi_bps), {})
    if orarie:  # le metriche si calcolano sui rendimenti giornalieri composti, i trade sulle barre orarie
        # B-006c: la prima seduta fuori campione può iniziare a metà giornata; il confronto parte dalla stessa barra,
        # altrimenti le ore ancora in campione di quel giorno entrano nel compra e tieni (proposta di Codex, 14/12).
        tasso = liquidita.giornalieri(tasso, r_wf.index)
        r_wf, r_bh = giornaliero(r_wf), giornaliero(r_bh[r_bh.index >= r_wf.index[0]])
    confronto_regimi = r_bh
    oos = riassunto(r_wf, p_wf, tasso)
    dsr = sharpe_deflazionato(liquidita.eccesso(r_wf, tasso), len(sharpe_tutti), sharpe_tutti)
    bh = riassunto(r_bh[r_bh.index >= r_wf.index[0]], pd.Series(1.0, index=r_bh.index), tasso)
    verdetto, motivo = giudica(oos, dsr, bh)
    quota = esposizione_media(p_wf)
    pe = pari_esposizione(r_bh[r_bh.index >= r_wf.index[0]], quota, tasso)
    avviso = avviso_indice(oos, ("compra e tieni a pari esposizione", pe)) if s.direzione != "short" else None
    if orarie and verdetto == "PROMOSSA":
        verdetto = "DA RIVEDERE"
        motivo = (f"supera le soglie, ma con barre orarie lo storico gratuito copre solo {anni:.1f} anni: "
                  "al massimo da rivedere").replace(".", ",", 1)
    return {**base, "verdetto": verdetto, "motivo": motivo,
            "fuori_campione": oos, "sharpe_deflazionato": dsr, "compra_e_tieni_stesso_periodo": bh,
            "esposizione_media": quota, "compra_e_tieni_pari_esposizione": pe, "avviso_indice": avviso,
            "scelte_walk_forward": scelte,
            "sharpe_in_campione_per_combinazione": dict(zip(tutti, sharpe_tutti)),
            "combinazioni": per_combinazione(s.combinazioni(), sharpe_tutti),
            "per_regime": per_regime(r_wf, confronto_regimi, regimi, tasso),
            "curva_fuori_campione": curva_settimanale(r_wf, r_bh)}


# ---------------------------------------------------------------- uscite

def _f(x, perc=False) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n.d."
    return (f"{x * 100:.1f}%" if perc else f"{x:.2f}").replace(".", ",")


def sezione_regimi(p: dict) -> str:
    righe = ["### Regime del cockpit fuori campione", "",
             "| | Rialzo | Neutro | Stress |", "|---|---:|---:|---:|"]
    for titolo, campo in [("Sedute", "giorni"), ("Media netta per seduta (pb)", "media_bps"),
                          ("Sharpe strategia", "sharpe"), ("Sharpe confronto", "sharpe_confronto"),
                          ("Esito sullo Sharpe", "esito")]:
        valori = [p["gruppi"][k][campo] for k in REGIMI]
        righe.append(f"| {titolo} | " + " | ".join(str(x) if campo in ("giorni", "esito") else _f(x)
                                                  for x in valori) + " |")
    righe.append("")
    if p["favorevole_solo_in"]:
        righe += [f"**Sharpe favorevole solo in {p['favorevole_solo_in']}.**", ""]
    fonte = (f"Storico settimanale ricostruito al {p['ultimo_dato']}, soggetto a revisioni. "
             "Per ogni seduta vale il venerdì precedente." if p["ultimo_dato"] else "Storico non disponibile.")
    if p.get("osservati"):
        fonte = (f"Regime osservato fino al {p['ultimo_dato']}. Venerdì precedente nella prima copia "
                 "ricevuta prima delle 09:00 di Roma il giorno della seduta.")
    righe.append(f"{fonte} Escluse {p['non_classificati']} sedute per dati mancanti o non validi. "
                 f"Servono {SEDUTE_MINIME_REGIME} sedute e due Sharpe calcolabili. "
                 f"Esito favorevole con Sharpe ≥ {_f(SHARPE_OOS_MINIMO)} e almeno pari al confronto "
                 f"meno {_f(MARGINE_SHARPE)}. La diagnosi non cambia la promozione.")
    return "\n".join(righe)


def riga_pari_esposizione(o: dict, pe: dict, nome: str = "Compra e tieni", tasso: str = "zero") -> str:
    differenza = o["max_drawdown"] - pe["max_drawdown"]
    esito = "uguale" if differenza == 0 else ("migliore" if differenza > 0 else "peggiore")
    resto = f"resto in liquidità a tasso {tasso}" if pe["quota"] <= 1 else "senza costo di finanziamento"
    return (f"{nome} a pari esposizione ({_f(pe['quota'], True)} investito, {resto}). "
            f"Rendimento annuo {_f(pe['rendimento_annuo'], True)}, Sharpe {_f(pe['sharpe'])}, "
            f"max drawdown {_f(pe['max_drawdown'], True)}. Il drawdown della strategia è {esito}. "
            "Il confronto è diagnostico e non cambia il verdetto.")


def sezione(e: dict, oggi: date) -> str:
    righe = [f"## Backtest ({oggi.isoformat()}, `desk backtest`)", "",
             f"**Verdetto: {e['verdetto']}** · {e['motivo']}.", ""]
    if "fuori_campione" in e:
        o, b = e["fuori_campione"], e["compra_e_tieni_stesso_periodo"]
        tasso = liquidita.FONTE if e.get("tasso_privo_di_rischio") == liquidita.FONTE else "zero"
        nota_tasso = ("Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). "
                      "Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. "
                      if tasso == liquidita.FONTE else "Tasso privo di rischio zero. ")
        righe += [f"| | Strategia (fuori campione) | {e.get('nome_confronto', 'Compra e tieni')} |", "|---|---:|---:|",
                  f"| Rendimento annuo | {_f(o['rendimento_annuo'], True)} | {_f(b['rendimento_annuo'], True)} |",
                  f"| Volatilità annua | {_f(o['volatilita_annua'], True)} | {_f(b['volatilita_annua'], True)} |",
                  f"| Sharpe | {_f(o['sharpe'])} | {_f(b['sharpe'])} |",
                  f"| Max drawdown | {_f(o['max_drawdown'], True)} | {_f(b['max_drawdown'], True)} |",
                  f"| Trade | {o['trade']} | 1 |", f"| Esposizione | {_f(o['esposizione'], True)} | 100,0% |", "",
                  f"Periodo fuori campione {o['dal']} → {o['al']} (walk-forward ancorata in {FOLD} blocchi). "
                  f"Sharpe deflazionato {_f(e['sharpe_deflazionato'])} su {e['tentativi']} tentativi. "
                  f"Costi {e['costi_bps']:g} bps per cambio. {nota_tasso}"
                  + ("Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. "
                     if e.get("barre") == "ora" else "")
                  + ("Esecuzione all'apertura della seduta dopo il segnale. " if e.get("esecuzione") == "apertura"
                     else "Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). ")
                  + f"Storia {_f(e['anni_di_storia']).rstrip('0').rstrip(',')} anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub "
                  "Actions."]
        if e.get("compra_e_tieni_pari_esposizione"):
            righe += ["", riga_pari_esposizione(o, e["compra_e_tieni_pari_esposizione"],
                                               e.get("nome_confronto", "Compra e tieni"), tasso)]
        if e.get("compra_e_tieni_pesi_medi"):
            righe += ["", riga_pari_esposizione(o, e["compra_e_tieni_pesi_medi"], "Pesi medi fissi", tasso)
                      .replace("a pari esposizione (", "della strategia (")]
        if e.get("avviso_indice"):
            righe += ["", f"**Avviso: {e['avviso_indice']}.** Per la promozione conta anche questo confronto "
                          "(CEO, 22/12); il verdetto non cambia da solo."]
        if e.get("contributo_nucleo"):
            from . import contributo_nucleo

            righe += ["", contributo_nucleo.riga(e["contributo_nucleo"])]
        if e.get("note"):
            righe += ["", e["note"]]
        if e.get("per_regime"):
            righe += ["", sezione_regimi(e["per_regime"])]
    return "\n".join(righe) + "\n"


def scrivi_nel_file(percorso: Path, e: dict, oggi: date) -> None:
    testo = percorso.read_text(encoding="utf-8")
    testo = re.sub(r"\n## Backtest \(.*?(?=\n## |\Z)", "\n", testo, flags=re.S).rstrip() + "\n\n"
    percorso.write_text(testo + sezione(e, oggi), encoding="utf-8")


# Chiusure stimate dall'ultima barra oraria (vedi `rammenda`): {ticker: [date]}. TUTTE = dall'inizio del processo,
# CORRENTI = azzerato dal paper prima di ogni strategia, per segnarle nella sua riga. Il paper rifà le curve da capo
# a ogni corsa, quindi appena Yahoo pubblica la chiusura ufficiale la stima sparisce da sola.
STIMATE_TUTTE: dict[str, list[str]] = {}
STIMATE_CORRENTI: dict[str, list[str]] = {}


def rammenda(giornaliere: pd.Series, orarie: pd.Series, oggi: pd.Timestamp | None = None) -> pd.Series:
    """Yahoo a volte non dà la chiusura giornaliera di una seduta recente (Xetra 18/12/2026: riga vuota; cripto 21/12)
    ma ha le barre orarie. Per ogni giorno coperto dalle barre orarie che non ha una chiusura giornaliera valida si
    usa l'ultima barra oraria del giorno (approssima la chiusura: manca l'asta finale). Le chiusure valide non si
    toccano; con `oggi` si escludono il giorno in corso e i successivi (barra non finita)."""
    g = giornaliere.dropna()
    o = orarie.dropna()
    if not len(o):
        return g
    ultime = o.groupby(pd.DatetimeIndex(o.index).normalize()).last()
    if oggi is not None:
        ultime = ultime[ultime.index < pd.Timestamp(oggi).normalize()]
    nuove = ultime[~ultime.index.isin(g.index)]
    if not len(nuove):
        return g
    out = pd.concat([g, nuove]).sort_index()
    out.attrs["rammendate"] = [str(d.date()) for d in nuove.index]
    return out


def rammenda_sedute(ticker: str, giornaliere: pd.Series, orarie: pd.Series,
                    oggi: pd.Timestamp | None = None) -> pd.Series:
    """Come `rammenda`, ma solo nei giorni in cui la borsa del titolo era aperta (config/calendario_borse.yaml): nelle
    feste Yahoo a volte dà barre orarie ferme, che non devono diventare una chiusura."""
    from . import calendario_borse as cb

    cal = cb.carica()
    b = cb.borsa(ticker, cal)
    o = orarie.dropna()
    if len(o):
        giorni = pd.DatetimeIndex(o.index).normalize()
        o = o[[cb.aperta(b, d.date(), cal) for d in giorni]]
    return rammenda(giornaliere, o, oggi)


def _europeo(ticker: str) -> bool:
    return "." in ticker and not ticker.startswith("^") and not ticker.endswith("=X")


def _cripto(ticker: str) -> bool:
    return ticker.endswith("-USD")


FUTURE = re.compile(r"(=F|\.(CMX|NYM|CBT|CME))$")


def _future(ticker: str) -> bool:
    return bool(FUTURE.search(ticker))


def senza_seduta_aperta(ticker: str, giornaliere: pd.Series, adesso: datetime) -> pd.Series:
    """Alle 18:00 di New York i future aprono la seduta del giorno dopo, ma fino a mezzanotte Yahoo scrive quel prezzo
    nella barra del giorno appena finito. Il 31/12/2026 alle 04:23 UTC il rame del 30/12 valeva 6,41 $ invece di 5,48:
    il dazio era arrivato a seduta chiusa. In quelle ore la barra si toglie e il rammendo la rifà dalle orarie."""
    ny = adesso.astimezone(ZoneInfo("America/New_York"))
    if not _future(ticker) or ny.hour < 18 or not len(giornaliere):
        return giornaliere
    return giornaliere[[g.date() != ny.date() for g in giornaliere.index]]


def senza_sera(ticker: str, orarie: pd.Series) -> pd.Series:
    """Barre orarie dei future (ora di New York) senza quelle dalle 17:00 in poi: sono già la seduta dopo."""
    if not _future(ticker) or not len(orarie):
        return orarie
    return orarie[pd.DatetimeIndex(orarie.index).hour < 17]


def _cambio(ticker: str) -> bool:
    return ticker.endswith("=X")


CAMBI_SFASATI_DAL = pd.Timestamp("2010-08-01")  # prima la chiusura di Yahoo è giusta (sei coppie controllate l'1/1/2027)


def chiusure_cambio(aperture: pd.Series, orarie: pd.Series | None, oggi: pd.Timestamp,
                    chiusure: pd.Series | None = None) -> pd.Series:
    """Chiusure giornaliere vere di un cambio (giorno UTC). Da agosto 2010 Yahoo scrive come «chiusura» di un cambio il
    prezzo di inizio giornata: il 31/12/2026 l'euro finisce a 1,0540 $ e la barra dice 1,0597. Ogni serie era quindi in ritardo
    di un giorno: dal 2011 la correlazione fra euro e indice del dollaro nello stesso giorno era −0,08 invece di −0,87.
    Vale l'ultima barra oraria, se il giorno arriva almeno alle 20; altrimenti l'apertura della barra giornaliera dopo.
    Prima di agosto 2010 restano le `chiusure` di Yahoo. Il giorno in corso non c'è mai."""
    a = aperture.dropna().sort_index()
    if not len(a):
        return a
    c = a.shift(-1)
    if chiusure is not None:
        v = chiusure.dropna().sort_index()
        c = v[v.index < CAMBI_SFASATI_DAL].combine_first(c)
    if orarie is not None and len(orarie.dropna()):
        o = orarie.dropna().sort_index()
        o = o[o.index.day_of_week < 5]
        intere = o[o.index.hour >= 20]
        c = (intere.groupby(intere.index.normalize()).last().combine_first(c)
             .combine_first(o.groupby(o.index.normalize()).last()))
    return c[(c.index >= a.index[0]) & (c.index < pd.Timestamp(oggi).normalize())].dropna()


def orarie_cambio(ticker: str) -> pd.Series | None:  # pragma: no cover - rete
    """Barre orarie degli ultimi 730 giorni in ora UTC: le barre giornaliere dei cambi aprono a mezzanotte UTC tutto l'anno."""
    import yfinance as yf

    try:
        h = yf.download(ticker, period="730d", interval="1h", auto_adjust=True, progress=False)
        o = h["Close"].iloc[:, 0] if isinstance(h["Close"], pd.DataFrame) else h["Close"]
        o.index = pd.DatetimeIndex(pd.to_datetime(o.index, utc=True)).tz_localize(None)
        return o
    except Exception:  # noqa: BLE001 - senza orarie il venerdì prende l'apertura del lunedì
        return None


def cambio_yahoo(ticker: str, df: pd.DataFrame, adesso: pd.Timestamp | None = None, orarie=orarie_cambio,
                 in_corso: bool = False) -> pd.DataFrame:
    """Barre giornaliere di Yahoo con la chiusura vera, se `ticker` è un cambio (`=X`); altrimenti `df` com'è.
    Va chiamata da chiunque scarichi i cambi da Yahoo. Massimo e minimo si allargano fino a contenere la chiusura.
    `in_corso` aggiunge in fondo la barra di oggi, che porta il prezzo del momento: per chi converte prezzi di oggi."""
    if not _cambio(ticker) or not len(df):
        return df
    adesso = pd.Timestamp.now(tz="UTC") if adesso is None else pd.Timestamp(adesso)
    idx = pd.DatetimeIndex(df.index)
    giorni = idx.tz_localize(None).normalize()
    out = df.set_axis(giorni)
    out = out[~giorni.duplicated(keep="last")]
    c = chiusure_cambio(out["Open"], orarie(ticker), adesso.tz_convert("UTC").tz_localize(None), out["Close"])
    oggi = out[out.index >= adesso.tz_convert("UTC").tz_localize(None).normalize()].tail(1)
    out = out.reindex(c.index).assign(Close=c)
    for colonna, limite in (("High", "max"), ("Low", "min")):
        if colonna in out:
            out[colonna] = getattr(out[[colonna, "Close"]], limite)(axis=1, skipna=False)
    if in_corso and len(oggi):
        out = pd.concat([out, oggi])
    return out if idx.tz is None else out.set_axis(out.index.tz_localize(idx.tz))


def _segna_stimate(ticker: str, c: pd.Series) -> None:
    date = c.attrs.get("rammendate") or []
    if date:
        STIMATE_TUTTE[ticker] = date
        STIMATE_CORRENTI[ticker] = date


def rammenda_yahoo(ticker: str, c: pd.Series, forza: bool = False) -> pd.Series:  # pragma: no cover - rete
    """Per titoli europei e cripto (o qualsiasi titolo con `forza`): barre orarie degli ultimi 10 giorni; per le cripto
    si toglie anche la barra giornaliera del giorno UTC in corso, che non è finita."""
    if not (forza or _europeo(ticker) or _cripto(ticker)):
        return c
    import yfinance as yf

    oggi = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    if _cripto(ticker):
        c = c[c.index < oggi]
    elif _future(ticker):  # dalle 18:00 di New York la seduta di oggi è finita e comincia quella di domani
        oggi = (pd.Timestamp.now(tz="America/New_York") + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    try:
        h = yf.download(ticker, period="10d", interval="60m", auto_adjust=True, progress=False)
        o = h["Close"].iloc[:, 0] if isinstance(h["Close"], pd.DataFrame) else h["Close"]
        idx = pd.to_datetime(o.index)
        if idx.tz is not None:
            idx = (idx.tz_convert("UTC") if _cripto(ticker) else
                   idx.tz_convert("America/New_York") if _future(ticker) else idx).tz_localize(None)
        o.index = idx
        c = rammenda_sedute(ticker, c, senza_sera(ticker, o), oggi)
    except Exception:  # noqa: BLE001 - senza orarie resta la serie giornaliera
        return c
    _segna_stimate(ticker, c)
    return c


def storico_yahoo(ticker: str, colonna: str = "Close", barre: str = "giorno") -> pd.Series:  # pragma: no cover
    import yfinance as yf

    if barre == "ora":  # Yahoo gratis: barre orarie solo per gli ultimi 730 giorni
        df = yf.download(ticker, period="730d", interval="1h", auto_adjust=True, progress=False)
    else:
        df = yf.download(ticker, period="max", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise ValueError(f"Nessuno storico per {ticker}")
    if isinstance(df.columns, pd.MultiIndex):
        df = df.droplevel(1, axis=1)
    if barre == "giorno":
        df = cambio_yahoo(ticker, df)
    c = df[colonna]
    indice = pd.to_datetime(c.index)
    if indice.tz is not None:
        indice = indice.tz_convert("America/New_York" if barre == "ora" else indice.tz).tz_localize(None)
    c.index = indice
    c = c.dropna()
    if barre == "giorno" and colonna == "Close":
        finite = senza_seduta_aperta(ticker, c, datetime.now(timezone.utc))
        c = rammenda_yahoo(ticker, finite, forza=len(finite) < len(c))
    return c


def carica_segnale(s: "Strategia", cartella_csv: Path | None = None) -> None:
    """Carica le fonti facoltative del backtest, da file locali oppure dalla rete."""
    liquidita.carica(s, cartella_csv)
    if not getattr(s, "segnale", None) or s.serie_segnale is not None:
        return
    if cartella_csv is not None:
        s.serie_segnale = storico_csv(Path(cartella_csv) / f"{s.segnale}.csv")
    else:  # pragma: no cover - rete
        s.serie_segnale = storico_yahoo(s.segnale, barre=s.barre)


def storico_csv(percorso: Path, nomi=("close", "chiusura", "adj close")) -> pd.Series:
    df = pd.read_csv(percorso)
    colonna = next(x for x in df.columns if x.lower() in nomi)
    data = next(x for x in df.columns if x.lower() in ("date", "data"))
    return pd.Series(df[colonna].to_numpy(dtype=float), index=pd.to_datetime(df[data])).sort_index()
