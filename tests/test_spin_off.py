import pandas as pd
import pytest

from desk import spin_off as so

G = pd.bdate_range("2020-01-01", periods=200)


def test_esito_entra_alla_20a_seduta_ed_esce_alla_120a():
    p = pd.Series(10.0, index=G[10:])
    p.iloc[50:] = 12.0
    spy = pd.Series(100.0, index=G)
    spy.iloc[100:] = 105.0
    e = so.esito(p, spy, G[0])
    assert e["fatto"] and e["giorno"] == str(G[10 + 19].date())
    assert e["eccesso"] == pytest.approx(0.20 - 0.05 - so.COSTO, abs=1e-5)


def test_simbolo_riusato_o_storia_corta_escluso():
    spy = pd.Series(100.0, index=G)
    vecchio = pd.Series(10.0, index=G)
    assert so.esito(vecchio, spy, G[150])["motivo"] == "simbolo con prezzi prima dello spin-off"
    assert not so.esito(pd.Series(10.0, index=G[:100]), spy, G[0])["fatto"]


def test_sintesi_chiede_40_eventi():
    r = [{"fatto": True, "giorno": f"2021-{1 + i % 12:02d}-10", "eccesso": 0.01 * (1 + i % 3)} for i in range(45)]
    assert so.sintesi(r)["verdetto"] == "passa"
    assert so.sintesi(r[:30])["verdetto"] == "eventi insufficienti"
