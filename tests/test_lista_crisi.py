import numpy as np
import pandas as pd
import pytest

from desk import lista_crisi as lc


def test_segnali_riarmo_solo_al_nuovo_massimo():
    v = [100.0] * 260 + [79.0] * 5 + [85.0] * 5 + [78.0] * 5 + [101.0] * 3 + [80.0] * 3
    s = lc.segnali(pd.Series(v))
    assert s == [260, 278]                     # il secondo calo a 78 non conta: manca il nuovo massimo


def test_netto_costi_e_tasse():
    assert lc.netto(0.10, True, 0.001) == pytest.approx(0.098 * 0.74)
    assert lc.netto(-0.10, True, 0.001) == pytest.approx(-0.102 * 0.74)
    assert lc.netto(-0.10, False, 0.001) == pytest.approx(-0.102)


def _dati():
    n = 600
    date = pd.bdate_range("2001-01-02", periods=n)
    rng = np.random.default_rng(1)
    spy = np.r_[np.full(300, 100.0), np.full(n - 300, 75.0)] * np.exp(rng.normal(0, 0.005, n))
    a = np.r_[np.full(300, 100.0), np.full(n - 300, 40.0)] * np.exp(rng.normal(0, 0.01, n))
    a[302:] = np.linspace(40, 80, n - 302)
    b = np.full(n, 50.0) * np.exp(rng.normal(0, 0.01, n))   # non crollato
    C = pd.DataFrame({"AAA": a, "BBB": b, "SPY": spy}, index=date)
    iv = pd.DataFrame({"ticker": ["AAA", "BBB", "ZZZ"], "company": ["A", "B", "Z"], "inizio": [date[0]] * 3,
                       "fine": [pd.NaT] * 3, "riusato": [False] * 3})
    return C, iv


def test_episodio_sceglie_i_crollati_e_conta_i_mancanti():
    C, iv = _dati()
    i = lc.segnali(C["SPY"])[0]
    e = lc.episodio(C, iv, i, np.random.default_rng(0))
    assert e["titoli"] == 1 and e["senza_prezzo"] == 1          # ZZZ non ha prezzi
    assert e["lordo_paniere"] > 0.5 and e["A"]["differenza"] > 0
    assert e["lordo_pessimista"] < e["lordo_paniere"]
    s = lc.sintesi([e])
    assert s["giudizio"].startswith("non decidibile")
