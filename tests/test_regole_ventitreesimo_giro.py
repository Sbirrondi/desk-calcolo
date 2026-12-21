"""Regola del regime da un rapporto di prezzi (rame/oro), dati finti senza rete."""

import pandas as pd
import pytest

from desk import portafogli as pf


def _dati():
    giorni = pd.bdate_range("2026-01-01", periods=30)
    rame = [4.0] * 20 + [5.0] * 10  # il rapporto sale sopra la media dalla seduta 20
    return pd.DataFrame({"XLI": 1.0, "XLB": 1.0, "XLU": 1.0, "XLP": 1.0,
                         "yahoo:HG=F": rame, "yahoo:GC=F": 2000.0}, index=giorni)


def test_ciclici_sopra_la_media_difensivi_sotto():
    p = pf.rapporto_regime(_dati(), media=10, ciclici="XLI, XLB")
    assert p.iloc[:9].isna().all().all()
    assert p.iloc[15][["XLU", "XLP"]].tolist() == [0.5, 0.5] and p.iloc[15]["XLI"] == 0
    assert p.iloc[20][["XLI", "XLB"]].tolist() == [0.5, 0.5] and p.iloc[20]["XLU"] == 0
    assert (p[["yahoo:HG=F", "yahoo:GC=F"]].dropna() == 0).all().all()
    assert p.iloc[20].sum() == pytest.approx(1.0)


def test_universo_controllato():
    with pytest.raises(ValueError):
        pf.rapporto_regime(_dati(), ciclici="SPY")
    with pytest.raises(ValueError):
        pf.rapporto_regime(_dati().drop(columns=["yahoo:GC=F"]), ciclici="XLI")
