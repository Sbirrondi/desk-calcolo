"""Carry dei titoli di Stato: scadenza lunga solo a curva inclinata (serie finte)."""

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf


def _dati(n=40, lungo=4.0, breve=3.0):
    i = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame({"TLT": np.linspace(100, 110, n), "SHY": np.linspace(80, 81, n),
                         "^TNX": np.full(n, lungo), "^IRX": np.full(n, breve)}, index=i)


def test_curva_inclinata_tiene_la_scadenza_lunga_sopra_la_soglia():
    p = pf.pendenza_curva(_dati(), soglia=0.5, ribilancio=1)
    assert p.iloc[-1]["TLT"] == 1 and p.iloc[-1]["SHY"] == 0
    p = pf.pendenza_curva(_dati(), soglia=1.5, ribilancio=1)  # pendenza 1 sotto la soglia
    assert p.iloc[-1]["SHY"] == 1 and p.iloc[-1]["TLT"] == 0


def test_indici_mai_comprati_e_non_guarda_avanti():
    c = _dati()
    c.iloc[21:, c.columns.get_loc("^IRX")] = 9.0
    p = pf.pendenza_curva(c, ribilancio=1)
    assert (p[["^TNX", "^IRX"]] == 0).all().all()
    assert p.iloc[20]["TLT"] == 1 and p.iloc[21]["SHY"] == 1
    pd.testing.assert_frame_equal(pf.pendenza_curva(c.iloc[:21], ribilancio=1), p.iloc[:21])


def test_universo_controllato():
    with pytest.raises(ValueError):
        pf.pendenza_curva(_dati().drop(columns=["^IRX"]))
