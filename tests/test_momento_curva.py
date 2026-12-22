"""B-175: obbligazioni per scadenza, momento relativo con il filtro sulla pendenza della curva (serie finte)."""

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf

P = {"finestra": 20, "salto": 0, "ribilancio": 1}


def _dati(n=60, lungo=4.0, breve=3.0):
    i = pd.bdate_range("2020-01-01", periods=n)
    t = np.arange(n)
    return pd.DataFrame({"SHY": 80 + 0.01 * t, "IEF": 100 + 0.05 * t, "TLT": 100 + 0.2 * t,
                         "^TNX": np.full(n, lungo), "^IRX": np.full(n, breve)}, index=i)


def test_curva_inclinata_tiene_la_scadenza_col_momento_migliore():
    p = pf.momento_curva(_dati(), **P)
    assert p.iloc[-1]["TLT"] == 1 and p.iloc[-1].sum() == 1
    assert p.iloc[10].isna().all()  # finestra non ancora piena


def test_curva_invertita_o_piatta_tutto_nella_scadenza_corta():
    for breve in (4.5, 4.0):
        p = pf.momento_curva(_dati(breve=breve), **P)
        assert p.iloc[-1]["SHY"] == 1 and p.iloc[-1].sum() == 1


def test_non_guarda_avanti_e_cambia_solo_ai_ribilanci():
    c = _dati()
    c.iloc[41:, c.columns.get_loc("^IRX")] = 9.0
    p = pf.momento_curva(c, finestra=20, salto=0, ribilancio=5)
    assert p.iloc[40]["TLT"] == 1 and p.iloc[44]["TLT"] == 1 and p.iloc[45]["SHY"] == 1  # ribilanci a 20, 25, ..., 45
    pd.testing.assert_frame_equal(pf.momento_curva(c.iloc[:41], finestra=20, salto=0, ribilancio=5), p.iloc[:41])


def test_indici_mai_comprati_e_universo_controllato():
    p = pf.momento_curva(_dati(), **P).dropna()
    assert (p[["^TNX", "^IRX"]] == 0).all().all()
    with pytest.raises(ValueError):
        pf.momento_curva(_dati().drop(columns="^IRX"), **P)
