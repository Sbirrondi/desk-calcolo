import numpy as np
import pandas as pd
import pytest

from desk import tre_eventi as te


def _iv():
    return pd.DataFrame({"ticker": ["AAA", "BBB", "BBBN"], "company": ["A", "B", "B"],
                         "inizio": pd.to_datetime(["2005-01-03", "2002-01-02", "2005-03-01"]),
                         "fine": pd.to_datetime([None, "2005-03-01", None]), "riusato": [False, False, False]})


def test_ingressi_toglie_i_cambi_di_simbolo():
    ev = te.ingressi(_iv())
    assert [t for t, _ in ev] == ["AAA", "BBB"]      # BBBN è lo stesso B con un altro simbolo


def test_operazioni_finestra_costi_e_appartenenza():
    date = pd.bdate_range("2005-01-03", periods=60)
    a = np.linspace(100, 130, 60)
    P = pd.DataFrame({"AAA": a, "SPY": np.full(60, 100.0)}, index=date)
    r = te.operazioni(P, [("AAA", date[0])], (0, 20))
    assert len(r) == 1 and r[0]["rendimento"] == pytest.approx(a[20] / a[0] - 1 - te.COSTO)
    r = te.operazioni(P, [("AAA", date[30])], (-10, -1), te.appartenenza(_iv()))
    assert r[0]["eccesso"] == pytest.approx(a[29] / a[20] - 1 - te.COSTO)
    assert te.operazioni(P, [("AAA", date[2])], (-10, -1)) == []   # prima dell'inizio dei prezzi


def test_sintesi_verdetto_e_tasse():
    righe = [{"ticker": "X", "evento": f"20{10 + i // 12:02d}-{i % 12 + 1:02d}-01",
              "rendimento": 0.02 + 0.001 * (i % 3), "spy": 0.0, "eccesso": 0.02 + 0.001 * (i % 3)} for i in range(60)]
    s = te.sintesi(righe)
    assert s["verdetto"] == "passa" and s["dopo_tasse"] == pytest.approx(s["rendimento_medio_netto_costi"] * 0.74)
    assert te.sintesi(righe[:10])["verdetto"] == "eventi insufficienti"


def test_cadute_tolgono_i_conti_e_il_mercato():
    date = pd.bdate_range("2010-01-04", periods=100)
    a = np.full(100, 100.0)
    a[10:] = 90.0            # −10% il giorno 10, senza conti
    a[50:] = 80.0            # −11% il giorno 50, con conti il giorno 51
    a[80:] = 70.0            # −12,5% il giorno 80, ma SPY −3%
    spy = np.full(100, 100.0)
    spy[80:] = 97.0
    P = pd.DataFrame({"AAA": a, "SPY": spy}, index=date)
    ev = te.cadute(P, {"AAA": [date[51]]})
    assert ev == [("AAA", date[10])]
    assert te.cadute(P, {}) == []


def test_rotture_dopo_una_base():
    date = pd.bdate_range("2010-01-04", periods=400)
    a = np.r_[np.linspace(100, 120, 100), np.full(200, 110.0), np.linspace(110, 130, 100)]
    P = pd.DataFrame({"AAA": a, "SPY": np.full(400, 100.0)}, index=date)
    ev = te.rotture(P)
    assert len(ev) >= 1 and ev[0][1] > date[300]
