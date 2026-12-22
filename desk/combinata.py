"""Portafoglio di strategie: combina i rendimenti **fuori campione** di più strategie del desk.

Blocco ```backtest``` con `componenti:` (file di `idee/strategie/`, anche solo il nome):

    componenti: [2026-12-13-rsi2-sp500.md, 2026-12-13-tendenza-cripto-cinque.md]
    regola: rischio_pari            # rischio_pari (pesi 1/volatilità) | pesi_uguali
    parametri: {vol_finestra: 60, ribilancio: 21}
    costi_bps: 5                    # sui ribilanciamenti tra le strategie (le componenti hanno già i loro costi)

Ogni componente passa la sua walk-forward (stessi parametri scelti dal motore); i rendimenti fuori campione si
uniscono sul periodo comune. I pesi si calcolano con la volatilità fino al giorno prima. Confronto: le stesse
componenti a pesi uguali, ribilanciate ogni giorno senza costi. Lo Sharpe deflazionato conta come tentativi **tutte**
le combinazioni di tutte le strategie esaminate dal desk (`tentativi_desk`), perché le componenti sono state scelte
proprio perché erano passate.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as bt
from . import portafogli as pf

REGOLE = ("rischio_pari", "pesi_uguali")


@dataclass
class StrategiaCombinata:
    componenti: list
    regola: str = "rischio_pari"
    parametri: dict = field(default_factory=dict)
    costi_bps: float = 5.0
    dal: object = None

    CAMPI = ("componenti", "regola", "parametri", "costi_bps", "dal")

    @classmethod
    def da_blocco(cls, dati: dict) -> "StrategiaCombinata":
        extra = set(dati) - set(cls.CAMPI)
        if extra:
            raise ValueError(f"Campi non ammessi nel blocco backtest: {', '.join(sorted(extra))}")
        return cls(**dati)

    def __post_init__(self):
        if not isinstance(self.componenti, list) or len(self.componenti) < 2:
            raise ValueError("componenti: almeno due file di strategie")
        if self.regola not in REGOLE:
            raise ValueError(f"regola: {' | '.join(REGOLE)}")

    @property
    def ticker(self) -> str:
        return "+".join(Path(x).stem for x in self.componenti)

    def combinazioni(self) -> list[dict]:
        return [dict(self.parametri)]


def pesi(r: pd.DataFrame, regola: str, vol_finestra: int = 60, ribilancio: int = 21) -> pd.DataFrame:
    """Pesi per il giorno t con le informazioni fino a t-1, fermi tra un ribilanciamento e l'altro."""
    if regola == "pesi_uguali":
        w = pd.DataFrame(1 / r.shape[1], index=r.index, columns=r.columns)
    else:
        vol = r.rolling(vol_finestra, min_periods=max(10, vol_finestra // 2)).std()
        # Una strategia rimasta a lungo in liquidità (es. TQQQ sotto la media nel 2022) ha volatilità recente quasi
        # zero: senza pavimento prenderebbe quasi tutto il peso proprio quando rientra, e il verdetto dipenderebbe dal
        # giorno di ribilancio. Pavimento: metà della sua volatilità su tutta la storia passata.
        pavimento = r.expanding(min_periods=max(10, vol_finestra // 2)).std() * 0.5
        inv = (1 / np.maximum(vol, pavimento)).replace([np.inf, -np.inf], np.nan)
        w = inv.div(inv.sum(axis=1), axis=0).shift(1)
    tieni = np.zeros(len(w), dtype=bool)
    validi = w.notna().all(axis=1).to_numpy()
    if validi.any():
        tieni[int(np.argmax(validi))::max(1, int(ribilancio))] = True
    return w.where(pd.Series(tieni, index=w.index), np.nan).ffill()


def a_feriali(r: pd.Series) -> pd.Series:
    """Rendimenti sui soli giorni feriali: sabato e domenica (cripto) si compongono nel lunedì, non si buttano."""
    r = r.astype(float)
    dow = r.index.day_of_week
    if (dow < 5).all():
        return r
    lunedi = r.index + pd.to_timedelta(np.where(dow >= 5, 7 - dow, 0), unit="D")
    return (1 + r.fillna(0)).groupby(lunedi).prod() - 1


def fuori_campione(s, storici) -> tuple[pd.Series, int, list[float]]:
    """(rendimenti fuori campione, trade fuori campione, Sharpe in campione di ogni combinazione) di una componente."""
    if isinstance(s, pf.StrategiaMulti):
        r, _, pos, _ = pf.walk_forward_multi(storici, s)
        trade = pf._trade_multi(pos)
        sh = [bt.sharpe(pf.rendimenti_multi(storici, s, p)[0]) for p in s.combinazioni()]
    else:
        c = storici.dropna().astype(float)
        if s.dal:
            c = c[c.index >= pd.Timestamp(s.dal)]
        r, pos, _ = bt.walk_forward(c, s)
        trade = bt._trade(pos)
        sh = [bt.sharpe(bt.rendimenti(c, s, p)[0]) for p in s.combinazioni()]
    r.index = pd.DatetimeIndex(r.index).normalize()
    return a_feriali(r), trade, sh


def esamina_combinata(s: StrategiaCombinata, flussi: dict[str, tuple[pd.Series, int, list[float]]],
                      tentativi_desk: int, *, regimi: bt.StoricoRegimi | None = None) -> dict:
    r = pd.DataFrame({k: v[0] for k, v in flussi.items()}).dropna()
    if s.dal:
        r = r[r.index >= pd.Timestamp(s.dal)]
    anni = len(r) / bt.GIORNI_ANNO
    base = {"ticker": s.ticker, "componenti": list(flussi), "regola": s.regola, "costi_bps": s.costi_bps,
            "tasso_privo_di_rischio": "zero (dichiarato)", "anni_di_storia": round(anni, 1),
            "tentativi": tentativi_desk, "storia_dal": str(r.index[0].date()) if len(r) else None}
    if anni < bt.ANNI_MINIMI:
        return {**base, "verdetto": "DATI INSUFFICIENTI",
                "motivo": f"le componenti hanno solo {anni:.1f} anni fuori campione in comune".replace(".", ",")}
    p = {"vol_finestra": 60, "ribilancio": 21, **s.parametri}
    w = pesi(r, s.regola, p["vol_finestra"], p["ribilancio"])
    valide = w.notna().all(axis=1)
    cambi = w.fillna(0).diff().abs().sum(axis=1)
    netti = ((w * r).sum(axis=1) - cambi * float(s.costi_bps) / 10_000)[valide]
    r_eq = r.mean(axis=1)[valide]
    trade = sum(v[1] for v in flussi.values())
    oos = bt.riassunto(netti, pd.Series(1.0, index=netti.index))
    oos["trade"] = trade
    oos["pesi_medi"] = {k: round(float(x), 3) for k, x in w[valide].mean().items()}
    tutti = [x for v in flussi.values() for x in v[2] if math.isfinite(x)]
    dsr = bt.sharpe_deflazionato(netti, max(tentativi_desk, len(tutti)), tutti)
    eq = bt.riassunto(r_eq, pd.Series(1.0, index=r_eq.index))
    verdetto, motivo = bt.giudica(oos, dsr, eq)
    corr = r.corr()
    media_corr = float((corr.to_numpy().sum() - len(corr)) / (len(corr) ** 2 - len(corr)))
    note = (f"Componenti: {', '.join(flussi)}; rendimenti fuori campione delle loro walk-forward, in comune dal "
            f"{base['storia_dal']}. Pesi medi: " + ", ".join(f"{k} {bt._f(v * 100)}%" for k, v in oos['pesi_medi'].items())
            + f". Correlazione media tra le componenti {bt._f(media_corr)}. Trade = somma dei trade delle componenti "
            f"nell'intero fuori campione. Lo Sharpe deflazionato conta {max(tentativi_desk, len(tutti))} tentativi "
            "(tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.")
    return {**base, "verdetto": verdetto, "motivo": motivo, "fuori_campione": oos, "sharpe_deflazionato": dsr,
            "compra_e_tieni_stesso_periodo": eq, "nome_confronto": "Componenti a pesi uguali", "note": note,
            "correlazioni": {k: {j: round(float(x), 2) for j, x in v.items()} for k, v in corr.to_dict().items()},
            "scelte_walk_forward": [], "combinazioni": [], "sharpe_in_campione_per_combinazione": {},
            "per_regime": bt.per_regime(netti, r_eq, regimi),
            "curva_fuori_campione": bt.curva_settimanale(netti, r_eq)}


def tentativi_del_desk(cartella: Path) -> int:
    n = 0
    for f in cartella.glob("*.md"):
        try:
            s = bt.leggi_strategia(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(s, StrategiaCombinata):
            n += len(s.combinazioni())
    return n


def risolvi(cartella: Path, nome: str) -> Path:
    p = Path(nome)
    for c in (p, cartella / p.name, cartella / f"{p.name}.md"):
        if c.is_file():
            return c
    raise FileNotFoundError(f"Componente non trovata: {nome}")


def esamina_file(percorso: Path, s: StrategiaCombinata, csv_dir=None, *, regimi: bt.StoricoRegimi | None = None) -> dict:
    from .paper import _storici

    cartella = percorso.parent
    flussi = {}
    for nome in s.componenti:
        f = risolvi(cartella, nome)
        comp = bt.leggi_strategia(f.read_text(encoding="utf-8"))
        if isinstance(comp, StrategiaCombinata):
            raise ValueError("una combinata non può contenere un'altra combinata")
        flussi[re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)] = fuori_campione(comp, _storici(comp, csv_dir))
    return esamina_combinata(s, flussi, tentativi_del_desk(cartella), regimi=regimi)
