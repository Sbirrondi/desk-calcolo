"""Regole del 15° giro: bassa volatilità e vicinanza ai massimi a 52 settimane (dati finti, senza rete)."""

import numpy as np
import pandas as pd

from desk import portafogli as pf


def _prezzi():
    giorni = pd.bdate_range("2020-01-01", periods=300)
    rng = np.random.default_rng(0)
    calmo = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, 300)))
    agitato = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, 300)))
    sale = np.linspace(50, 150, 300)
    scende = np.linspace(150, 50, 300)
    return pd.DataFrame({"CALMO": calmo, "AGITATO": agitato, "SALE": sale, "SCENDE": scende}, index=giorni)


def test_bassa_volatilita_sceglie_i_calmi():
    p = pf.bassa_volatilita(_prezzi(), finestra=63, primi=1, ribilancio=21).dropna()
    assert set(p.columns[p.iloc[-1] > 0]) <= {"CALMO", "SALE", "SCENDE"}
    assert p.iloc[-1]["AGITATO"] == 0 and abs(p.iloc[-1].sum() - 1) < 1e-9


def test_vicino_massimi_sceglie_chi_sale():
    p = pf.vicino_massimi(_prezzi(), finestra=252, primi=1, ribilancio=21).dropna()
    assert p.iloc[-1]["SALE"] == 1.0 and p.iloc[-1]["SCENDE"] == 0
    assert p.index[0] >= _prezzi().index[251]  # nessun peso prima di avere la finestra intera


def test_regole_registrate():
    assert pf.REGOLE_MULTI["bassa_volatilita"] is pf.bassa_volatilita
    assert pf.REGOLE_MULTI["vicino_massimi"] is pf.vicino_massimi
