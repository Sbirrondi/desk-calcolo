"""Finestre mobili del banco. Tutte le decisioni precedono la prima barra valutata."""

import hashlib
import math
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import backtest as bt
from . import liquidita
from .banco_stat import monte_carlo, statistiche_dsr
from .banco_strategie import COSTI_PB, Caso

# Periodi per anno, lunghezza IS, lunghezza OOS. Le ore si raggruppano per seduta.
FINESTRE = {"ora": (252, 126, 63), "giorno": (252, 756, 252), "settimana": (52, 156, 52)}


def periodi(r, barre: str):
    return bt.giornaliero(r) if barre == "ora" else r


def _sharpe(r, anno):
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(anno)) if sd > 0 and r.min() != r.max() else None


def finestre(netti: pd.DataFrame, barre: str) -> list[dict]:
    """Stessi giorni per tutte le varianti, almeno due verifiche complete fino a oggi."""
    anno, durata, passo = FINESTRE[barre]
    r = periodi(netti, barre)
    n = (len(r) - durata) // passo
    if n < 2:
        raise ValueError("storico insufficiente per due finestre fuori campione")
    scelte = []
    for i in range(len(r) - n*passo, len(r), passo):
        storia = r.iloc[i - durata:i]
        valori = [_sharpe(storia[k], anno) for k in storia]
        # Parità o nessuna dispersione in allenamento: prima variante dichiarata.
        vincente = max(range(len(valori)), key=lambda k: -math.inf if valori[k] is None else valori[k])
        scelte.append({
            "dal_is": str(storia.index[0].date()), "al_is": str(storia.index[-1].date()),
            "dal": str(r.index[i].date()), "al": str(r.index[i + passo - 1].date()),
            "variante": vincente, "sharpe_is": valori[vincente],
        })
    return scelte


def _annuo(r, anno):
    if (r <= -1).any():
        return -1.0
    return float(np.expm1(np.log1p(r.to_numpy()).mean() * anno))


def tassi_banco(indice, barre, dtb3, sedute=None, cambio=None):
    """Interesse noto prima della barra. Nessun riempimento a zero prima della copertura."""
    if dtb3 is None or dtb3.dropna().empty:
        return None
    serie = dtb3.dropna()
    giorni = indice
    if barre == "settimana":
        if sedute is None:
            return None
        giorni = sedute[(sedute > indice[0] - pd.Timedelta(days=7)) & (sedute <= indice[-1])]
    if (giorni.empty or serie.index[0] >= giorni[0].normalize()
            or serie.index[-1] < giorni[-1].normalize() - pd.Timedelta(days=7)):
        return None
    fonte = SimpleNamespace(liquidita=liquidita.FONTE, serie_liquidita=serie)
    tassi = liquidita.tassi(fonte, giorni)
    if barre == "settimana":
        tassi = (1 + tassi).resample("W-FRI").prod(min_count=1).reindex(indice) - 1
    if cambio is not None:
        # USD per euro. Il cambio precedente è quello della precedente
        # barra del paniere, anche quando due mercati chiudono in giorni diversi.
        tassi = (1 + tassi) * (cambio.shift(1) / cambio).reindex(indice) - 1
    return tassi if np.isfinite(tassi).all() else None


def _eccesso(r, tasso):
    # La divisione di due prezzi può lasciare rumore numerico su una replica esatta.
    e = liquidita.eccesso(r, tasso)
    return e.mask(e.abs() < 1e-14, 0.)


def _con_tbill(tassi, barre, pos, netti, doppi, riferimento, quota, scelte, griglia, esposizioni, seme):
    """Si congelano eseguiti e costi. Solo la parte non investita incassa il tasso."""
    anno = FINESTRE[barre][0]
    cassa = (1 - pos.abs().sum(axis=1)).clip(lower=0) * tassi
    totale = netti + cassa
    rf = periodi(tassi, barre)
    r = periodi(totale, barre)
    extra = _eccesso(r, rf)
    stress = _eccesso(periodi(doppi + cassa, barre), rf)
    bh = periodi(riferimento + max(0, 1 - quota) * tassi, barre)
    annuo, passivo = _annuo(r, anno), _annuo(bh, anno)
    prove = []
    for k, esposizione in enumerate(esposizioni):
        residuo = (1 - esposizione.reindex(tassi.index)).clip(lower=0)
        fissa = griglia[k].reindex(tassi.index) + residuo * tassi
        prove.append(_sharpe(_eccesso(periodi(fissa, barre), rf), anno))
    return {
        "annuo": annuo, "annuo_tasso": _annuo(rf, anno), "annuo_eccesso": _annuo(extra, anno),
        "annuo_pari_esposizione": passivo, "vantaggio_passivo": annuo - passivo,
        "annuo_costi_doppi": _annuo(stress, anno), "stat": statistiche_dsr(extra, anno),
        "prove_sharpe": prove, "monte_carlo": monte_carlo(totale, pos, seme),
        "finestre": [{"rendimento_oos": float((1 + extra.loc[x["dal"]:x["al"]]).prod() - 1)}
                     for x in scelte],
    }


def prova(caso: Caso, *, dtb3=None, sedute=None, cambio=None) -> dict:
    """Precalcola solo segnali causali. Cambia i pesi al confine e ripaga i costi reali."""
    barre = caso.barre
    anno = FINESTRE[barre][0]
    obiettivi = [caso.obiettivi(p) for p in caso.parametri]
    simulazioni = [caso.simula(p, COSTI_PB) for p in obiettivi]
    griglia = pd.concat([r for r, _ in simulazioni], axis=1, ignore_index=True).dropna()
    if griglia.empty or not np.isfinite(griglia.to_numpy()).all():
        raise ValueError("nessun rendimento valido per la griglia")
    if not griglia.index.equals(caso.prezzi.loc[griglia.index[0]:].index):
        raise ValueError("serie interrotta dopo il riscaldamento degli indicatori")
    scelte = finestre(griglia, barre)
    dal = scelte[0]["dal"]
    indice = griglia.loc[dal:].index
    pesi = pd.concat([obiettivi[x["variante"]].loc[x["dal"]:x["al"]] for x in scelte]).reindex(indice)
    # Partenza in liquidità. Le finestre successive ereditano il portafoglio,
    # anche se il parametro vincente è cambiato.
    netti, pos = caso.simula(pesi, COSTI_PB)
    doppi, _ = caso.simula(pesi, 2 * COSTI_PB)
    if not netti.index.equals(indice) or not doppi.index.equals(indice):
        raise ValueError("barre mancanti durante l'esecuzione")

    quota = float(pos.abs().sum(axis=1).mean())
    riferimento = caso.riferimento().reindex(indice) * quota
    if not all(np.isfinite(s).all() for s in (netti, doppi, riferimento)):
        raise ValueError("rendimenti fuori campione non finiti")
    r, stress, bh = (periodi(x, barre) for x in (netti, doppi, riferimento))
    for x in scelte:
        tratto = r.loc[x["dal"]:x["al"]]
        x["sharpe_oos"] = _sharpe(tratto, anno)
        x["rendimento_oos"] = float((1 + tratto).prod() - 1)
    # Il DSR finale usa anche le varianti scartate, misurate sugli stessi
    # periodi OOS. Questi numeri non rientrano nella scelta dei parametri.
    fisse = periodi(griglia.loc[dal:], barre)
    tentativi = [_sharpe(fisse[k], anno) for k in fisse]
    chiave = f"{caso.regola}/{caso.mercato}/{barre}".encode()
    seme = int.from_bytes(hashlib.sha256(chiave).digest()[:4], "big")
    mc = monte_carlo(netti, pos, seme)
    tassi = tassi_banco(indice, barre, dtb3, sedute, cambio)
    tbill = None
    if tassi is not None:
        esposizioni = [p.abs().sum(axis=1) for _, p in simulazioni]
        tbill = _con_tbill(tassi, barre, pos, netti, doppi, riferimento, quota, scelte,
                           griglia, esposizioni, seme)
    return {
        "tbill": tbill, "vantaggio_passivo": _annuo(r, anno) - _annuo(bh, anno),
        "universo": list(caso.prezzi), "passivo_pesi_uguali": caso.negoziabili(),
        "parametri": caso.parametri, "finestre": scelte,
        "prove_sharpe": tentativi, "stat": statistiche_dsr(r, anno),
        "annuo": _annuo(r, anno), "drawdown": bt.max_drawdown(netti),
        "annuo_costi_doppi": _annuo(stress, anno), "sharpe_costi_doppi": _sharpe(stress, anno),
        "esposizione": quota, "annuo_pari_esposizione": _annuo(bh, anno),
        "sharpe_pari_esposizione": _sharpe(bh, anno),
        "monte_carlo": {"seme": seme, **mc},
    }
