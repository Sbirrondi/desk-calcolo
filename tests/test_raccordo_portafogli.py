"""B-006b, limiti sui pesi finali e continuità fra blocchi fuori campione."""

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf


def test_vol_obiettivo_limita_la_somma_dei_pesi_assoluti():
    a = 100 * np.cumprod(1 + np.tile([0.001, 0.002], 32))
    c = pd.DataFrame({"A": a, "B": 100.0}, index=pd.bdate_range("2026-01-05", periods=len(a)))
    s = pf.StrategiaMulti(list(c), "momento_relativo", direzione="long_short", vol_obiettivo=0.1, leva_max=1)
    _, lordo, pos = pf.rendimenti_multi(c, s, {"finestra": 1, "salto": 0, "primi": 1, "ribilancio": 1})
    assert len(lordo) and np.allclose(lordo, 1)
    assert np.allclose(pos[["A", "B"]], [0.5, -0.5])


def _due_blocchi(vix, rendimenti, **uscite):
    a = np.array(rendimenti)
    c = pd.DataFrame({"A": 100 * np.cumprod(1 + a), "B": 100 * np.cumprod(1 - a), "^VIX": vix},
                     index=pd.bdate_range("2026-01-05", periods=len(a)))
    s = pf.StrategiaMulti(list(c), "scambio_livello", parametri={"sopra": "A", "sotto": "B"},
                          prove={"soglia": [10, 30]}, costi_bps=10, **uscite)
    r, _, pos, scelte = pf.walk_forward_multi(c, s, fold=3)
    assert [x["parametri"]["soglia"] for x in scelte] == [10, 30]
    return r, pos


def test_cambio_parametri_paga_la_rotazione_dalle_posizioni_effettive():
    r, pos = _due_blocchi(20, [0, .01, .02, .01, -.02, -.01, -.02, -.01, 0, 0, 0, 0])
    assert pos["A"].iloc[3] == pos["B"].iloc[4] == 1
    assert r.iloc[4] == pytest.approx(-0.002)  # prezzi fermi, 10 pb per uscire da A e 10 per entrare in B


def test_cambio_parametri_non_riapre_la_posizione_scaduta_a_segnale_invariato():
    # Con soglia 10, A è già scaduta. Ricalcolando il passato con 30 sembrerebbe un nuovo ingresso.
    r, pos = _due_blocchi([20, 20, 20, 5, 35, 20, 20, 35, 35, 35, 35, 35],
                          [0, .01, .02, .01, 0, -.02, -.02, -.05, 0, 0, 0, 0], sedute_max=2)
    assert pos["A"].tolist() == [0, 1, 1, 0, 0, 0, 0, 0]
    assert r.iloc[3] == pytest.approx(-0.001)
    assert r.iloc[4] == pytest.approx(0)
