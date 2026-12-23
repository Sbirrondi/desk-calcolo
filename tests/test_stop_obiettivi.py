import numpy as np
import pandas as pd
import pytest

from desk import stop_obiettivi as so


def _arr(*x):
    return np.array(x, dtype=float)


def test_stop_toccato_dal_minimo_esce_al_livello():
    c = _arr(98, 95, 92, 110)
    o, h, l = c.copy(), c + 1, _arr(97, 89, 91, 109)
    p = so.percorso(o, h, l, c, 100.0, stop=-0.10)
    assert p["uscita"] == "stop" and p["r"] == pytest.approx(-0.10) and not p["salto"]
    assert p["finale"] == pytest.approx(0.10)                 # uscito appena prima del recupero


def test_salto_oltre_lo_stop_esce_all_apertura():
    c = _arr(99, 80, 85)
    o = _arr(99, 82, 85)
    p = so.percorso(o, c + 1, _arr(98, 79, 84), c, 100.0, stop=-0.10)
    assert p["uscita"] == "stop" and p["salto"] and p["r"] == pytest.approx(-0.18)


def test_obiettivo_e_stesso_giorno_vince_lo_stop():
    c = _arr(105, 125, 130)
    p = so.percorso(c, _arr(106, 131, 131), c - 1, c, 100.0, obiettivo=0.30)
    assert p["uscita"] == "obiettivo" and p["r"] == pytest.approx(0.30)
    p2 = so.percorso(_arr(100), _arr(135), _arr(85), _arr(100), 100.0, stop=-0.10, obiettivo=0.30)
    assert p2["uscita"] == "stop"


def test_netto_con_costi_e_credito_delle_perdite():
    assert so.netto(0.10) == pytest.approx((0.10 - so.COSTO) * 0.74)
    assert so.netto(-0.10) == pytest.approx((-0.10 - so.COSTO) * 0.74)


def test_operazioni_e_resoconto_su_dati_finti():
    date = pd.bdate_range("2000-01-03", periods=600)
    rng = np.random.default_rng(1)
    C = pd.DataFrame({"AAA": 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 600))),
                      "BBB": 50 * np.exp(np.cumsum(rng.normal(0, 0.04, 600)))}, index=date)
    O, H, L = C.shift(1).fillna(C), C * 1.01, C * 0.99
    iv = pd.DataFrame({"ticker": ["AAA", "BBB"], "company": ["A", "B"], "inizio": [date[0]] * 2,
                       "fine": [pd.NaT] * 2, "riusato": [False, False]})
    ops = so.operazioni(O, H, L, C, iv)
    assert len(ops["nessuno"]) == len(ops["stop_10"]) > 0
    r = so.resoconto(ops)
    assert "tutti" in r and "differenza_media" in r["tutti"]["stop_10"]
    assert r["tutti"]["stop_10"]["giudizio"] in {"utile", "dannosa", "indifferente"}
