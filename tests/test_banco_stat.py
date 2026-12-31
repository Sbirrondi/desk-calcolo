"""Banco di prova B-040. Riferimenti semplici su percorsi costruiti, senza rete."""

import json
import math

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk.banco_stat import deflazionato, monte_carlo, sovradattamento, statistiche_dsr


def test_monte_carlo_come_riordinare_percorsi_interi():
    # Una barra iniziale fuori mercato. Ogni blocco include la prima barra
    # piatta con il costo di uscita. I primi due hanno anche massimi interni.
    prefisso = [-0.01]
    episodi = [[0.08, -0.07, 0.02, -0.005], [-0.09, 0.05, -0.005],
               [-0.03, -0.005], [0.14, -0.005], [0.03, -0.01]]
    r = pd.Series(prefisso + sum(episodi, []))
    pos = pd.DataFrame({"A": [0, 1, 1, 1, 0, 1, 1, 0, 1, 0, 1, 0, -1, -1]})
    rng = np.random.default_rng(42)
    perdite = []
    for _ in range(1000):
        ordine = rng.permutation(len(episodi))
        percorso = pd.Series(prefisso + sum((episodi[i] for i in ordine), []))
        perdite.append(bt.max_drawdown(percorso))
    p05, mediano = np.quantile(perdite, [0.05, 0.5])
    mc = monte_carlo(r, pos, 42)
    assert mc == pytest.approx({"trade": 5, "giri": 1000, "drawdown_p05": p05, "drawdown_mediano": mediano})
    assert mc["drawdown_p05"] < mc["drawdown_mediano"] < 0
    assert mc == monte_carlo(r, pos, 42)
    json.dumps(mc, allow_nan=False)


def test_portafoglio_ribilanciamento_inversione_e_rotazione():
    # Resta un'unica operazione finché almeno una gamba prosegue nello stesso verso.
    pos = pd.DataFrame({"A": [1, .6, .2, 0, 0, 1], "B": [0, .4, .8, 1, -1, 0]})
    r = pd.Series([0.0, 0.1, -0.25, 0.5, 0.1, 0.03])
    mc = monte_carlo(r, pos, 9, 20)
    # Il drawdown interno del primo trade non sparisce col suo guadagno finale.
    assert mc == pytest.approx({"trade": 3, "giri": 20, "drawdown_p05": -.25, "drawdown_mediano": -.25})


@pytest.mark.parametrize(("pesi", "attesi"), [([], 0), ([0, 0], 0), ([0, 1, 1, 0], 1)])
def test_meno_di_due_trade(pesi, attesi):
    mc = monte_carlo(pd.Series(np.zeros(len(pesi))), pd.DataFrame({"A": pesi}), 17)
    assert mc == {"trade": attesi, "giri": 0, "drawdown_p05": None, "drawdown_mediano": None}


def test_monte_carlo_controlla_date_e_capitale():
    r = pd.Series([0.01, 0, -1])
    pos = pd.DataFrame({"A": [1, 0, 1]})
    with pytest.raises(ValueError):
        monte_carlo(r, pos.iloc[::-1], 0)
    assert monte_carlo(r, pos, 0)["drawdown_p05"] is None


def test_monte_carlo_piu_lotti_con_ultimo_incompleto():
    # Oltre 100.000 celle, da invertire a ogni barra. Controllo anche che
    # il generatore non riparta dallo stesso seme all'inizio di ogni lotto.
    r = pd.Series(np.random.default_rng(38).normal(0.001, 0.02, 151))
    pos = pd.DataFrame({"A": (-1) ** np.arange(len(r))})
    mc = monte_carlo(r, pos, 3)
    rng = np.random.default_rng(3)
    percorsi = np.stack([rng.permutation(r) for _ in range(1000)])
    capitale = np.cumprod(1 + percorsi, axis=1)
    picchi = np.maximum(1, np.maximum.accumulate(capitale, axis=1))
    cadute = (capitale / picchi - 1).min(axis=1)
    assert mc["drawdown_p05"] == pytest.approx(np.quantile(cadute, .05))
    assert mc["drawdown_mediano"] == pytest.approx(np.median(cadute))


def test_dsr_su_tutti_i_tentativi_come_motore_giornaliero():
    r = pd.Series([.01, -.004, .008, -.005, -.002, .003] * 10)
    stat = statistiche_dsr(r, 252)
    assert stat["sharpe"] == pytest.approx(bt.sharpe(r))
    prove = [stat["sharpe"], -0.7, 0.0, 0.8, 4.1]
    dsr = deflazionato(json.loads(json.dumps(stat, allow_nan=False)), prove, 252)
    assert dsr == pytest.approx(bt.sharpe_deflazionato(r, len(prove), prove))
    assert 0 < dsr < deflazionato(stat, [stat["sharpe"]], 252) < 1
    assert deflazionato(stat, prove + [float("nan")], 252) == pytest.approx(dsr)


def test_dsr_converte_le_prove_alla_frequenza_della_cella():
    r = pd.Series([.01, -.005, -.002, .003, -.003] * 25)
    stat = statistiche_dsr(r, 52)
    prove = [stat["sharpe"], 1.0, -1.4]
    sr0 = bt.sharpe_massimo_atteso(3, np.var(prove, ddof=1) / 52)
    atteso = bt.sharpe_probabilistico(r.mean() / r.std(), len(r), r.skew(), r.kurt() + 3, sr0)
    assert stat["sharpe"] == pytest.approx(r.mean() / r.std() * math.sqrt(52))
    assert deflazionato(stat, prove, 52) == pytest.approx(atteso)
    assert deflazionato(stat, [], 52) is None


@pytest.mark.parametrize("valori", [[], [.01, -.01, .02], [.1] * 10, [0, .1, np.inf, -.1]])
def test_dsr_non_stimabile_json_valido(valori):
    stat = statistiche_dsr(pd.Series(valori, dtype=float), 252)
    assert deflazionato(stat, [0.1, 0.2], 252) is None
    json.dumps(stat, allow_nan=False)


def test_sovradattamento_fra_caso_puro_e_vantaggio_vero():
    # Probabilità che la regola migliore del passato finisca nella metà peggiore dopo (Bailey e altri, 2017).
    rng = np.random.default_rng(5)
    caso = [sovradattamento(rng.normal(size=(6, 20)))["pbo"] for _ in range(200)]
    assert 0.45 < np.mean(caso) < 0.55
    vero = rng.normal(0, 0.01, size=(6, 20))
    vero[:, 7] += 0.2
    x = sovradattamento(vero)
    assert x == {"pbo": 0.0, "in_perdita": 0.0, "divisioni": 20, "blocchi": 6, "regole": 20}
    # Chi vince in metà della storia perde nell'altra metà: la scelta sul passato inganna sempre.
    alterna = np.array([[1, -1, 0], [1, -1, 0], [-1, 1, 0], [-1, 1, 0.0]])
    assert sovradattamento(alterna)["pbo"] >= 1 / 3
    # Con blocchi dispari si scarta il più vecchio; troppo pochi dati non danno un numero.
    assert sovradattamento(np.vstack([np.full(20, 9.0), vero]))["pbo"] == 0.0
    assert sovradattamento(vero[:3]) is None and sovradattamento(vero[:, :1]) is None
