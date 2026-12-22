import pandas as pd

from desk.backtest import _europeo, rammenda


def test_rammenda_aggiunge_solo_dopo_l_ultima_chiusura():
    g = pd.Series([1.0, 2.0, float("nan")], pd.to_datetime(["2026-12-16", "2026-12-17", "2026-12-21"]))
    o = pd.Series([1.9, 2.05, 2.1, 2.2, 2.3],
                  pd.to_datetime(["2026-12-17 15:00", "2026-12-17 16:00", "2026-12-18 15:00", "2026-12-18 16:00",
                                  "2026-12-21 16:00"]))
    r = rammenda(g, o)
    assert list(r.index.strftime("%Y-%m-%d")) == ["2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    assert r["2026-12-17"] == 2.0 and r["2026-12-18"] == 2.2 and r["2026-12-21"] == 2.3
    assert r.attrs["rammendate"] == ["2026-12-18", "2026-12-21"]


def test_rammenda_senza_orarie_o_gia_aggiornata():
    g = pd.Series([1.0, 2.0], pd.to_datetime(["2026-12-17", "2026-12-18"]))
    assert rammenda(g, pd.Series(dtype=float)).equals(g)
    o = pd.Series([1.5], pd.to_datetime(["2026-12-18 16:00"]))
    assert len(rammenda(g, o)) == 2


def test_europeo():
    assert _europeo("EXV1.DE") and _europeo("ISP.MI")
    assert not _europeo("SPY") and not _europeo("EURUSD=X") and not _europeo("^STOXX50E")
