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


def test_la_sera_dei_future_non_diventa_la_chiusura_del_giorno():
    # 31/12/2026, 04:23 UTC = 23:23 a New York: Yahoo dava 6,4095 $ come rame del 30/12, chiuso a 5,48 prima del dazio
    from datetime import datetime, timezone

    from desk.backtest import rammenda_sedute, senza_seduta_aperta, senza_sera
    g = pd.Series([5.4355, 6.4095], pd.to_datetime(["2026-12-29", "2026-12-30"]))
    sera, giorno = datetime(2026, 12, 31, 4, 23, tzinfo=timezone.utc), datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    for t in ("HG=F", "HGH27.CMX"):
        finite = senza_seduta_aperta(t, g, sera)
        assert list(finite.index.strftime("%Y-%m-%d")) == ["2026-12-29"]
        assert len(senza_seduta_aperta(t, g.tz_localize("America/New_York"), sera)) == 1  # come arriva da Yahoo
        assert len(senza_seduta_aperta(t, g, giorno)) == 2  # di giorno la barra è della seduta giusta
        o = pd.Series([5.49, 5.48, 6.2, 6.41], pd.to_datetime(["2026-12-30 15:00", "2026-12-30 16:00",
                                                               "2026-12-30 18:00", "2026-12-30 23:00"]))
        r = rammenda_sedute(t, finite, senza_sera(t, o), pd.Timestamp("2026-12-31"))
        assert r["2026-12-30"] == 5.48 and r.attrs["rammendate"] == ["2026-12-30"]
    assert len(senza_seduta_aperta("SPY", g, sera)) == 2 and len(senza_seduta_aperta("EURUSD=X", g, sera)) == 2
    assert len(senza_sera("SPYL.DE", o)) == 4


def test_la_chiusura_dei_cambi_e_l_apertura_della_barra_dopo():
    # Yahoo, 31/12/2026: euro/dollaro aperto a 1,0597 e finito a 1,0540, ma la «chiusura» pubblicata è 1,0597
    from desk.backtest import chiusure_cambio
    giorni = pd.to_datetime(["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01"])
    a = pd.Series([1.0673, 1.0626, 1.0597, 1.0552], giorni)
    c = chiusure_cambio(a, None, pd.Timestamp("2027-01-01"))
    assert c.to_dict() == {giorni[0]: 1.0626, giorni[1]: 1.0597, giorni[2]: 1.0552}  # oggi non è finito: non c'è


def test_la_chiusura_del_venerdi_viene_dalle_orarie():
    from desk.backtest import chiusure_cambio
    a = pd.Series([1.07, 1.08, 1.10], pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21"]))
    o = pd.Series([1.079, 1.081, 1.085, 1.095, 1.12],
                  pd.to_datetime(["2026-12-17 15:00", "2026-12-18 12:00", "2026-12-18 21:00", "2026-12-20 23:00", "2026-12-22 03:00"]))
    c = chiusure_cambio(a, o, pd.Timestamp("2026-12-22"))
    assert c["2026-12-17"] == 1.08          # le orarie si fermano alle 15: vale l'apertura del giorno dopo
    assert c["2026-12-18"] == 1.085         # venerdì: l'ultima oraria, non l'apertura di lunedì
    assert pd.Timestamp("2026-12-20") not in c.index  # la domenica non è una seduta
    assert pd.Timestamp("2026-12-21") not in c.index  # finito, ma senza la barra dopo né orarie: manca, non si inventa
    assert chiusure_cambio(a, None, pd.Timestamp("2026-12-22"))["2026-12-18"] == 1.10  # senza orarie resta il lunedì


def test_la_barra_dopo_una_festa_apre_tardi_e_le_orarie_vincono():
    # 31/12/2026: l'ultima oraria dice 1,0540; la barra dell'1/1, giorno di festa, nasce alle 04:29 a 1,0552
    from desk.backtest import chiusure_cambio
    a = pd.Series([1.0597, 1.0552], pd.to_datetime(["2026-12-31", "2027-01-01"]))
    o = pd.Series([1.0541, 1.0540], pd.to_datetime(["2026-12-31 21:00", "2026-12-31 22:00"]))
    assert chiusure_cambio(a, o, pd.Timestamp("2027-01-01")).to_dict() == {pd.Timestamp("2026-12-31"): 1.0540}
    prima = pd.concat([pd.Series([1.07], pd.to_datetime(["2024-02-01 23:00"])), o])  # le orarie partono prima delle giornaliere
    assert len(chiusure_cambio(a, prima, pd.Timestamp("2027-01-01"))) == 1
    assert chiusure_cambio(a[:0], o, pd.Timestamp("2027-01-01")).empty


def test_la_chiusura_dei_cambi_dalle_orarie_riempie_i_giorni_senza_barra():
    from desk.backtest import chiusure_cambio
    a = pd.Series([1.0673, float("nan"), 1.0697], pd.to_datetime(["2026-12-24", "2026-12-25", "2026-12-28"]))
    o = pd.Series([1.0700, 1.0698, 1.0675], pd.to_datetime(["2026-12-24 22:00", "2026-12-25 20:00", "2026-12-28 23:00"]))
    c = chiusure_cambio(a, o, pd.Timestamp("2026-12-29"))
    assert c.to_dict() == {pd.Timestamp("2026-12-24"): 1.07, pd.Timestamp("2026-12-25"): 1.0698, pd.Timestamp("2026-12-28"): 1.0675}


def test_prima_di_agosto_2010_la_chiusura_di_yahoo_resta():
    from desk.backtest import chiusure_cambio
    giorni = pd.to_datetime(["2010-07-29", "2010-07-30", "2010-08-02", "2010-08-03"])
    a, v = pd.Series([1.30, 1.31, 1.32, 1.33], giorni), pd.Series([1.308, 1.305, 1.3201, 1.3301], giorni)
    assert list(chiusure_cambio(a, None, pd.Timestamp("2010-08-04"), v)) == [1.308, 1.305, 1.33]


def test_cambio_yahoo_tocca_solo_i_cambi():
    from desk.backtest import cambio_yahoo
    giorni = pd.to_datetime(["2026-12-30", "2026-12-31", "2027-01-01"]).tz_localize("Europe/London")
    df = pd.DataFrame({"Open": [1.0626, 1.0597, 1.0552], "High": 1.07, "Low": 1.05, "Close": [1.0629, 1.0597, 1.0552]}, giorni)
    adesso = pd.Timestamp("2027-01-01 04:23", tz="UTC")
    assert cambio_yahoo("SPY", df, adesso, orarie=lambda t: None) is df
    r = cambio_yahoo("EURUSD=X", df, adesso, orarie=lambda t: None)
    assert list(r["Close"]) == [1.0597, 1.0552] and list(r["High"]) == [1.07, 1.07]
    stretto = cambio_yahoo("EURUSD=X", df.assign(Low=1.0580), adesso, orarie=lambda t: None)
    assert list(stretto["Low"]) == [1.0580, 1.0552]  # il minimo di Yahoo non contiene sempre la fine del giorno
    assert r.index.tz is not None and [g.date().isoformat() for g in r.index] == ["2026-12-30", "2026-12-31"]
    assert list(df["Close"]) == [1.0629, 1.0597, 1.0552]  # l'originale non cambia
    vivo = cambio_yahoo("EURUSD=X", df, adesso, orarie=lambda t: None, in_corso=True)
    assert list(vivo["Close"]) == [1.0597, 1.0552, 1.0552] and vivo.index[-1].date().isoformat() == "2027-01-01"
    sera = cambio_yahoo("EURUSD=X", df, pd.Timestamp("2027-01-02 04:23", tz="UTC"), in_corso=True,
                        orarie=lambda t: pd.Series([1.0549], [pd.Timestamp("2027-01-01 21:00")]))
    assert list(sera["Close"]) == [1.0597, 1.0552, 1.0549]  # giorno finito: niente barra doppia
