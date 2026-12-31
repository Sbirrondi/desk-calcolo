"""B-040. Statistiche fuori campione del banco di prova."""

import itertools
import math

import numpy as np
import pandas as pd

from . import backtest as bt


def _inizi_trade(pos: pd.DataFrame) -> np.ndarray:
    """Un episodio continua se almeno una gamba mantiene il segno.

    Il ribilanciamento non spezza il trade. Una rotazione completa o
    un'inversione apre un nuovo episodio. Le barre piatte e gli eventuali
    costi d'uscita restano in coda al precedente.
    """
    segni = np.sign(pos.fillna(0).to_numpy(dtype=float))
    inizio = (segni != 0).any(axis=1)
    inizio[1:] &= ~((segni[1:] != 0) & (segni[1:] == segni[:-1])).any(axis=1)
    return np.flatnonzero(inizio)


def monte_carlo(r: pd.Series, pos: pd.DataFrame, seme: int, giri: int = 1000) -> dict:
    """Permuta interi trade senza reinserimento. Il capitale finale è invariato.

    In log-capitale ogni caduta parte da un picco interno al trade oppure
    anteriore. Il peggior drawdown interno è comune a tutte le permutazioni.
    Per quello tra trade bastano saldo, massimo e minimo di ciascun episodio.
    """
    if not pos.index.equals(r.index):
        raise ValueError("Rendimenti e posizioni devono avere le stesse barre")
    inizi = _inizi_trade(pos)
    n = len(inizi)
    rend = r.to_numpy(dtype=float)
    if n < 2 or giri <= 0 or not np.isfinite(rend).all() or (rend <= -1).any():
        return {"trade": n, "giri": 0, "drawdown_p05": None, "drawdown_mediano": None}

    curva = np.r_[0., np.log1p(rend).cumsum()]
    base = curva[inizi]
    saldo = np.diff(np.r_[base, curva[-1]])
    alti = np.maximum(0, np.maximum.reduceat(curva[1:], inizi) - base)
    bassi = np.minimum(0, np.minimum.reduceat(curva[1:], inizi) - base)
    # Il tratto prima del primo ingresso non si sposta.
    picco_iniziale = curva[:inizi[0] + 1].max()
    interno = 0.
    limiti = np.r_[0, inizi, len(r)]
    for i, j in zip(limiti[:-1], limiti[1:]):
        tratto = curva[i:j + 1]
        interno = min(interno, (tratto - np.maximum.accumulate(tratto)).min())

    rng = np.random.default_rng(seme)
    cadute = np.empty(giri)
    lotto = max(1, 100_000 // n)  # limita le matrici temporanee anche su serie orarie
    for i in range(0, giri, lotto):
        forma = (min(lotto, giri - i), n)
        ordine = rng.permuted(np.broadcast_to(np.arange(n), forma), axis=1)
        partenze = np.empty(forma)
        partenze[:, 0] = base[0]
        partenze[:, 1:] = base[0] + np.cumsum(saldo[ordine[:, :-1]], axis=1)
        picchi = np.empty(forma)
        picchi[:, 0] = picco_iniziale
        picchi[:, 1:] = partenze[:, :-1] + alti[ordine[:, :-1]]
        np.maximum.accumulate(picchi, axis=1, out=picchi)
        cadute[i:i + lotto] = np.min(partenze + bassi[ordine] - picchi, axis=1)

    p05, mediano = np.quantile(np.expm1(np.minimum(interno, cadute)), [.05, .5])
    return {"trade": n, "giri": giri, "drawdown_p05": float(p05), "drawdown_mediano": float(mediano)}


def statistiche_dsr(r: pd.Series, periodi: int) -> dict:
    """Momenti della cella, sufficienti per il DSR una volta riuniti i lotti."""
    r = r.dropna()
    nd = {"n": len(r), "sharpe": None, "asimmetria": None, "curtosi": None}
    if periodi <= 0 or len(r) < 4 or not np.isfinite(r).all() or r.min() == r.max():
        return nd
    sr = float(r.mean() / r.std(ddof=1) * math.sqrt(periodi))
    asimmetria, curtosi = float(r.skew()), float(r.kurt() + 3)
    if not all(map(math.isfinite, (sr, asimmetria, curtosi))):
        return nd
    return {"n": len(r), "sharpe": sr, "asimmetria": asimmetria, "curtosi": curtosi}


def deflazionato(stat: dict, sharpe_annui: list[float], periodi: int) -> float | None:
    """DSR di Bailey e López de Prado su tutte le prove con Sharpe stimabile.

    Come in vectorbt/returns/metrics.py, la soglia e lo Sharpe della cella
    sono espressi per barra. La curtosi non è in eccesso. Si contano le prove
    anche se correlate, ipotesi prudente sul numero di tentativi indipendenti.
    """
    if periodi <= 0 or stat["sharpe"] is None:
        return None
    prove = np.asarray(sharpe_annui, dtype=float)
    prove = prove[np.isfinite(prove)]
    if not len(prove):
        return None
    var = float(np.var(prove, ddof=1)) / periodi if len(prove) > 1 else 0.
    soglia = bt.sharpe_massimo_atteso(len(prove), var)
    dsr = bt.sharpe_probabilistico(stat["sharpe"] / math.sqrt(periodi), stat["n"],
                                   stat["asimmetria"], stat["curtosi"], soglia)
    return dsr if math.isfinite(dsr) else None


def sovradattamento(blocchi: np.ndarray) -> dict | None:
    """Probabilità di sovradattamento (Bailey, Borwein, López de Prado e Zhu, 2017), righe = periodi, colonne = regole.

    Si divide la storia in tutte le metà possibili. In ognuna si sceglie la regola migliore e si guarda dove finisce
    nell'altra metà: `pbo` è la quota di volte in cui cade nella metà peggiore. A caso vale circa 0,5.
    """
    m = np.asarray(blocchi, dtype=float)
    if len(m) % 2:
        m = m[1:]
    s, n = m.shape
    if s < 4 or n < 2 or not np.isfinite(m).all():
        return None
    sotto, perdite = [], []
    for scelta in itertools.combinations(range(s), s // 2):
        dentro = np.zeros(s, dtype=bool)
        dentro[list(scelta)] = True
        dopo = m[~dentro].mean(axis=0)
        k = int(m[dentro].mean(axis=0).argmax())
        rango = (dopo < dopo[k]).sum() + ((dopo == dopo[k]).sum() + 1) / 2
        sotto.append(rango / (n + 1) <= 0.5)
        perdite.append(dopo[k] <= 0)
    return {"pbo": float(np.mean(sotto)), "in_perdita": float(np.mean(perdite)), "divisioni": len(sotto),
            "blocchi": s, "regole": n}
