import numpy as np
import pandas as pd
import pytest

from desk import crolli as cr


def test_dopo_tasse_guadagno_e_perdita():
    assert cr.dopo_tasse(1.5, 1.0, True) == pytest.approx(1.5 - 0.26 * 0.5)
    assert cr.dopo_tasse(0.4, 1.0, True) == pytest.approx(0.4 + 0.26 * 0.6)
    assert cr.dopo_tasse(0.4, 1.0, False) == pytest.approx(0.4)


def test_confronto_recupero_e_spostamento():
    t = np.array([50.0, 60, 80, 101, 90])        # acquisto a 100, crollo a 50, torna sopra 100 poi chiude 90
    s = np.array([100.0, 105, 110, 115, 120])
    e = cr.confronto(t, s, 100.0)
    assert e["recupero"] and e["rimasto"] == pytest.approx(0.5)
    assert e["tenere_B"] == pytest.approx(0.90 - cr.ORDINE)
    assert e["tenere_A"] == pytest.approx(0.90 + 0.26 * 0.10 - cr.ORDINE)
    spy = 0.5 * 1.2
    assert e["spostare_B"] == pytest.approx(spy - 0.26 * 0.1 - 2 * cr.ORDINE)
    assert e["spostare_A"] == pytest.approx(spy - 0.26 * 0.1 + 0.26 * 0.5 - 2 * cr.ORDINE)


def test_eventi_un_episodio_per_titolo_e_sintesi():
    date = pd.bdate_range("2000-01-03", periods=1300)
    base = np.linspace(100, 100, 1300)
    a = base.copy()
    a[300:] = 40.0                                  # crollo del 60% dopo l'acquisto
    a[800:] = 120.0
    C = pd.DataFrame({"AAA": a, "SPY": np.linspace(100, 150, 1300)}, index=date)
    C.iloc[:260, 0] = 100 * np.exp(np.random.default_rng(0).normal(0, 0.01, 260)).cumprod() / 1.0
    iv = pd.DataFrame({"ticker": ["AAA"], "company": ["A"], "inizio": [date[0]], "fine": [pd.NaT], "riusato": [False]})
    ev = cr.eventi(C, iv, soglie=(0.5,), orizzonti=(252,))
    assert len(ev) == 1 and ev[0]["crollo"] == str(date[300].date())
    s = cr.sintesi(ev)
    assert s["crollo_50_anni_1_tutti"]["A"]["giudizio"] == "eventi insufficienti"


def test_per_crisi_toglie_i_periodi_e_conta_i_mesi():
    ev = []
    for mese, diff in (("2008-10", 0.5), ("2008-11", 0.4), ("2015-05", -0.1), ("2016-02", 0.0), ("2018-12", 0.1)):
        for _ in range(3):
            ev.append({"soglia": 0.5, "orizzonte": 252, "crollo": f"{mese}-15", "tenere_A": 1.0 + diff,
                       "spostare_A": 1.0})
    r = cr.per_crisi(ev, 0.5, 252)
    assert r["tutto"]["mesi_distinti"] == 5 and r["solo_2008-2009"]["eventi"] == 6
    assert r["senza_2008-2009"]["differenza_media"] == pytest.approx(0.0, abs=1e-9)
    assert r["fuori_da_tutte_le_crisi"]["eventi"] == 9
