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


def test_rammenda_riempie_un_buco_in_mezzo_ed_esclude_oggi():
    g = pd.Series([1.0, 2.0, 2.5], pd.to_datetime(["2026-12-19", "2026-12-20", "2026-12-22"]))
    o = pd.Series([2.1, 2.2, 2.6], pd.to_datetime(["2026-12-21 22:00", "2026-12-21 23:00", "2026-12-22 04:00"]))
    r = rammenda(g, o, pd.Timestamp("2026-12-22"))
    assert r["2026-12-21"] == 2.2 and r.attrs["rammendate"] == ["2026-12-21"]
    assert r["2026-12-22"] == 2.5  # la giornaliera resta: qui la toglie solo rammenda_yahoo per le cripto


def test_paper_segna_le_chiusure_stimate():
    from desk import backtest as bt
    from desk.paper import _nota_strategia
    s = pd.Series([1.0])
    s.attrs["rammendate"] = ["2026-12-18"]
    bt._segna_stimate("EXV1.DE", s)
    assert bt.STIMATE_CORRENTI["EXV1.DE"] == ["2026-12-18"]
    assert "stimata" in _nota_strategia({"chiusure_stimate": {"EXV1.DE": ["2026-12-18"]}})
    bt.STIMATE_CORRENTI.clear(); bt.STIMATE_TUTTE.clear()


def test_rammenda_non_inventa_chiusure_nei_giorni_di_festa():
    # 24/12/2026 Xetra è chiusa: una barra oraria di Yahoo quel giorno non diventa una chiusura
    from desk.backtest import rammenda_sedute
    g = pd.Series([1.0], pd.to_datetime(["2026-12-23"]))
    o = pd.Series([1.1, 1.2], pd.to_datetime(["2026-12-24 10:00", "2026-12-28 16:00"]))
    r = rammenda_sedute("SPYL.DE", g, o, pd.Timestamp("2026-12-29"))
    assert list(r.index.strftime("%Y-%m-%d")) == ["2026-12-23", "2026-12-28"]
    assert r.attrs["rammendate"] == ["2026-12-28"]
    # le cripto non hanno feste
    r = rammenda_sedute("BTC-USD", g, o, pd.Timestamp("2026-12-29"))
    assert r.attrs["rammendate"] == ["2026-12-24", "2026-12-28"]
