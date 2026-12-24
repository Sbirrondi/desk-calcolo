import pandas as pd
import pytest

from desk import fine_lockup as fl

G = pd.bdate_range("2020-01-02", periods=300)


def test_scoperto_da_meno_5_a_piu_1_intorno_al_giorno_180():
    p = pd.Series(10.0, index=G)
    ipo = G[0]
    g0 = G[G >= ipo + pd.Timedelta(days=180)][0]
    i0 = G.get_loc(g0)
    p.iloc[i0 - 4:] = 9.0
    spy = pd.Series(100.0, index=G)
    e = fl.esito(p, spy, ipo)
    assert e["fatto"] and e["giorno0"] == str(g0.date()) and e["ingresso"] == str(G[i0 - 5].date())
    assert e["netto"] == pytest.approx(0.10 - fl.COSTO, abs=1e-5)
    assert e["contro_spy"] == pytest.approx(0.10 - fl.COSTO, abs=1e-5)


def test_esclusioni_scritte_prima():
    spy = pd.Series(100.0, index=G)
    assert fl.esito(pd.Series(dtype=float), spy, G[0])["motivo"] == "nessun prezzo"
    assert fl.esito(pd.Series(10.0, index=G[30:]), spy, G[0])["motivo"] == "primo prezzo lontano dall'IPO"
    assert fl.esito(pd.Series(10.0, index=G), spy, G[40])["motivo"] == "primo prezzo lontano dall'IPO"
    assert fl.esito(pd.Series(2.0, index=G), spy, G[0])["motivo"] == "prezzo sotto 3 $"
    assert fl.esito(pd.Series(10.0, index=G[:100]), spy, G[0])["motivo"] == "storia troppo corta"


def test_sintesi_soglie():
    buoni = [{"fatto": True, "ipo": f"{2016 + i % 8}-{1 + i % 12:02d}-10", "giorno0": f"{2016 + i % 8}-{1 + i % 12:02d}-10",
              "netto": 0.02 + 0.01 * (i % 3), "contro_spy": 0.01} for i in range(160)]
    s = fl.sintesi(buoni)
    assert s["verdetto"] == "regge" and s["casi"] == 160
    assert fl.sintesi(buoni[:100])["verdetto"] == "non decidibile"
    misti = [dict(r, netto=(0.03 if r["ipo"] < "2020" else -0.01)) for r in buoni]
    assert fl.sintesi(misti)["verdetto"] == "scartata"


def test_elenco_letto_e_senza_doppioni():
    ev = fl.eventi()
    assert len(ev) > 600 and len({t for t, _ in ev}) == len(ev)
