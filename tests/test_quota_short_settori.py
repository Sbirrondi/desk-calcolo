"""B-171. Settori sottopesati quando la quota di volume short è anormalmente alta, dati finti."""

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf


def _dati(n=300):
    giorni = pd.bdate_range("2020-01-01", periods=n)
    settori = ["XLK", "XLF", "XLE", "XLV"]
    d = {x: 100.0 for x in settori}
    for x in settori:
        d[f"finra:{x}"] = np.tile([0.50, 0.52], n // 2)
    d["finra:XLE"] = d["finra:XLE"].copy()
    d["finra:XLE"][-10:] = 0.70  # quota short di XLE molto sopra la sua storia
    return pd.DataFrame(d, index=giorni)


def test_toglie_i_settori_con_la_quota_short_piu_alta():
    p = pf.quota_short_settori(_dati(), esclusi=1, finestra=100, ribilancio=1)
    ultimo = p.iloc[-1]
    assert ultimo["XLE"] == 0
    assert ultimo[["XLK", "XLF", "XLV"]].tolist() == pytest.approx([1 / 3] * 3)
    assert (p.filter(like="finra:").dropna() == 0).all().all()
    assert p.iloc[:40][["XLK", "XLF", "XLE", "XLV"]].isna().all().all()


def test_universo_controllato():
    with pytest.raises(ValueError):
        pf.quota_short_settori(_dati().drop(columns=["finra:XLV"]))
    with pytest.raises(ValueError):
        pf.quota_short_settori(_dati(), esclusi=4)
