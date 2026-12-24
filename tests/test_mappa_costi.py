import pytest

from desk import mappa_costi as m


def test_minimi_e_spread_etf():
    # Xetra 2,19 € su 1.000 € = 0,219% a lato, più 1 pb di mezzo spread, due lati
    assert m.andata_ritorno("etf_ucits_sp500", 1000) == pytest.approx(2 * (2.19 / 1000 + 0.0001))
    assert m.andata_ritorno("etf_ucits_sp500", 5000) < m.andata_ritorno("etf_ucits_sp500", 1000)


def test_tassa_italiana_solo_all_acquisto():
    a = m.andata_ritorno("azioni_italia", 10000)
    assert a == pytest.approx(2 * (0.0005 + 0.0005) + 0.002)


def test_freno_annuo_e_rinnovi():
    c = m.andata_ritorno("etf_ucits_settore", 1000)
    assert m.freno_annuo("etf_ucits_settore", 1000, 21) == pytest.approx(100 * c * 12)
    f = m.andata_ritorno("micro_future_sp500", 1000)
    assert m.freno_annuo("micro_future_sp500", 1000, 252) == pytest.approx(100 * f * (1 + 4 * 0.75))


def test_fisco_e_soglia_del_caso():
    assert 0.3 < m.freno_fiscale() < 1.0
    assert m.soglia_caso(300, 1) == pytest.approx(2.91, abs=0.03)
    assert m.zona(0.4) == "viva" and m.zona(1.0) == "stretta" and m.zona(3) == "morta"


def test_strumento_di_londra_e_non_comprabili():
    from desk import mappa_costi as m
    assert m.strumento_di("QQQ3.L") == "etf_ucits_settore"
    assert m.non_comprabili_ue(["QQQ3.L", "TQQQ", "^PUT", "cboeidx:BXM"]) == ["TQQQ", "^PUT", "cboeidx:BXM"]


def test_motivo_solo_misura():
    from desk import mappa_costi as m
    assert "9 punti" in m.motivo_ue(["SOXL"]) and m.motivo_ue(["XYZ"]) == "XYZ"
