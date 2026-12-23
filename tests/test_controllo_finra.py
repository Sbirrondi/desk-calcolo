import numpy as np
import pandas as pd
import pytest

from desk import controllo_finra as cf


def test_il_dato_del_venerdi_vale_dalla_prima_seduta_dopo_anche_dopo_una_festa():
    sedute = pd.DatetimeIndex(["2024-01-12", "2024-01-16", "2024-01-17"])  # lunedì 15/1 borsa chiusa
    q = pd.Series([0.5, 0.6], index=pd.to_datetime(["2024-01-12", "2024-01-16"]))
    d = cf.disponibile(q, sedute)
    assert list(d.index.strftime("%m-%d")) == ["01-16", "01-17"] and list(d) == [0.5, 0.6]


def test_due_righe_nello_stesso_giorno_fermano_il_controllo():
    r = pd.DataFrame({"data": ["2024-01-02"] * 2, "simbolo": ["SPY"] * 2, "short": [1, 2], "totale": [2, 4]})
    with pytest.raises(ValueError):
        cf.quota_short(r)


def test_zeta_usa_solo_il_passato():
    x = np.arange(20, dtype=float)
    z1 = cf.zeta(x, media=2, finestra=6)
    x2 = x.copy(); x2[-1] = 1000
    z2 = cf.zeta(x2, media=2, finestra=6)
    assert np.allclose(z1[:-1], z2[:-1], equal_nan=True) and z1[-1] != z2[-1]


def test_isteresi_esce_sopra_1_5_e_rientra_sotto_1_con_verso_meno_uno():
    z = np.array([np.nan, 0.0, 1.2, 1.6, 1.2, 0.9, 0.5])
    assert list(cf.stati(z, entrata=-1.0, uscita=-1.5, verso=-1)[1:]) == [1, 1, 0, 0, 1, 1]


def test_la_decisione_di_oggi_prende_il_rendimento_di_domani_e_paga_i_costi():
    p = pd.Series([100, 110, 121, 121.0], index=pd.bdate_range("2024-01-01", periods=4))
    st = pd.Series([0.0, 1.0, 1.0, 0.0], index=p.index)
    sim = cf.simula(p, st, costi_bps=10)
    assert sim["pos"].tolist() == [0, 0, 1, 1]
    assert sim["r"].iloc[1] == 0 and sim["r"].iloc[2] == pytest.approx(0.10 - 0.001)


def test_confronto_segnala_scarti_oltre_cinque_centesimi():
    m = {"sharpe": 0.80, "esposizione": 0.72, "uscite": ["2020-02-24"]}
    assert not cf.confronta(m, {"sharpe": 0.84, "esposizione": 0.70, "uscite": ["2020-02-24"]})["allarme"]
    c = cf.confronta(m, {"sharpe": 0.87, "esposizione": 0.72, "uscite": ["2020-02-25"]})
    assert c["allarme"] and c["uscite_solo_mie"] == ["2020-02-24"]
