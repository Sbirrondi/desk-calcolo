"""Regola del picco del VIX (dati finti, senza rete)."""

import pandas as pd
import pytest

from desk import portafogli as pf


def _dati():
    giorni = pd.bdate_range("2026-01-01", periods=40)
    vix = [15.0] * 40
    vix[25] = 30.0  # picco: 30 / media 20 gg (~15,75) > 1,3
    return pd.DataFrame({"SPY": 100.0, "^VIX": vix}, index=giorni)


def test_compra_dopo_il_picco_per_n_sedute():
    c = _dati()
    p = pf.picco_vix(c, media=20, soglia=1.3, sedute=3)
    assert p["SPY"].iloc[:19].isna().all()  # media non ancora pronta
    attivi = list(p.index[p["SPY"] > 0])
    assert attivi == list(c.index[25:28])
    assert (p["^VIX"].dropna() == 0).all()


def test_senza_picco_resta_fuori_e_universo_controllato():
    c = _dati()
    c["^VIX"] = 15.0
    assert pf.picco_vix(c, sedute=5)["SPY"].dropna().sum() == 0
    with pytest.raises(ValueError):
        pf.picco_vix(c[["SPY"]])
    assert "picco_vix" in pf.REGOLE_MULTI
