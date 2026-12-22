import numpy as np
import pandas as pd
import pytest

from desk import ucits


def test_costo_con_il_minimo_di_xetra():
    # 1.000 € su una gamba: 1,25 € = 12,5 pb, più lo spread
    assert ucits.costo_bps(1000, 1, 2.0) == pytest.approx(14.5)
    # 3 gambe: ordini da 333 €, 37,5 pb
    assert ucits.costo_bps(1000, 3, 0.0) == pytest.approx(37.5)
    # ordini grandi: vale lo 0,05%
    assert ucits.costo_bps(30000, 1, 0.0) == pytest.approx(5.0)


def test_la_decisione_usa_si_esegue_in_europa_il_giorno_dopo():
    us = pd.bdate_range("2026-01-05", periods=6)
    tenuti = pd.DataFrame({"SPY": [0, 0, 1, 1, 1, 0]}, index=us, dtype=float)  # deciso la sera del 6/1, tenuto il 7/1
    eu = us
    t = ucits.tenuti_in_europa(ucits.decisi(tenuti), eu)
    # deciso la sera del 6/1 (USA) → comprato alla chiusura europea del 7/1 → tenuto dall'8/1
    assert t.loc["2026-01-07", "SPY"] == 0 and t.loc["2026-01-08", "SPY"] == 1
    # deciso di uscire la sera del 9/1 → venduto in Europa il 12/1 (lunedì) → fuori dal 13/1 (fuori dalla serie)
    assert t.loc["2026-01-12", "SPY"] == 1


def test_confronta_stessi_prezzi_poca_differenza():
    giorni = pd.bdate_range("2015-01-01", periods=1500)
    rng = np.random.default_rng(3)
    p = pd.Series(100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(giorni))), index=giorni)
    sopra = (p > p.rolling(50).mean()).astype(float)
    tenuti = sopra.shift(1).to_frame("SPY")
    esito = ucits.confronta(tenuti, p.to_frame("SPY"), p.to_frame("SXR8.DE"), {"SPY": "SXR8.DE"}, 5, 5)
    assert esito["mappa"] == {"SPY": "SXR8.DE"}
    assert esito["usa"]["sedute"] > 1000 and esito["ucits"]["sharpe"] is not None
    assert abs(esito["scarto_sharpe"]) < 1.0
