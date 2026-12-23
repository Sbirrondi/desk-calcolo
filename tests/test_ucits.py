import numpy as np
import pandas as pd
import pytest

from desk import ucits


def test_costo_con_il_minimo_della_borsa():
    # Xetra, 1.000 € su una gamba: 2,19 € con le tasse di borsa = 21,9 pb, più lo spread stimato
    assert ucits.costo_bps(1000, 1, "ZPDF.DE") == pytest.approx(21.9 + ucits.SPREAD_BPS_ALTRI)
    # 3 gambe su Xetra: ordini da 333 €, 65,7 pb
    assert ucits.costo_bps(1000, 3, "ZPDF.DE") - ucits.SPREAD_BPS_ALTRI == pytest.approx(65.7)
    # Londra in dollari: minimo 1,70 $ = 1,45 € a 1,17
    assert ucits.costo_bps(1000, 1, "CSPX.L", eurusd=1.17) == pytest.approx(1.70 / 1.17 * 10 + 2.0)
    # ordini grandi: vale lo 0,05%
    assert ucits.costo_bps(30000, 1, "SXR8.DE") == pytest.approx(5.0 + 2.0)


def test_in_euro_converte_solo_le_quote_in_dollari():
    g = pd.bdate_range("2026-01-05", periods=3)
    p = pd.DataFrame({"CSPX.L": [100.0, 101, 102], "ZPDF.DE": [50.0, 50, 50]}, index=g)
    fx = pd.Series([1.0, 1.25, 1.25], index=g)
    e = ucits.in_euro(p, fx)
    assert e["CSPX.L"].tolist() == pytest.approx([100.0, 80.8, 81.6]) and e["ZPDF.DE"].tolist() == [50.0] * 3


def test_curva_paper_parte_dopo_il_giorno_registrato():
    g = pd.bdate_range("2026-12-21", periods=5)
    p = pd.DataFrame({"CSPX.L": [100.0, 101, 102, 103, 104]}, index=g)
    t = pd.DataFrame({"CSPX.L": [1.0] * 5}, index=g)
    c = ucits.curva_paper(t, p, "2026-12-22", costo=0.0)
    assert c["curva"][0][0] == "2026-12-23" and c["trade"] == 1
    assert c["rendimento"] == pytest.approx(104 / 101 - 1)  # dalla chiusura del giorno registrato
    d = pd.DataFrame({"SPY": [0.0, 1.0]}, index=g[:2])
    assert ucits.posizione(d, {"SPY": "CSPX.L"}) == "lungo CSPX.L 100%"


def test_la_decisione_usa_si_esegue_in_europa_il_giorno_dopo():
    us = pd.bdate_range("2026-01-05", periods=6)
    tenuti = pd.DataFrame({"SPY": [0, 0, 1, 1, 1, 0]}, index=us, dtype=float)  # deciso la sera del 6/1, tenuto il 7/1
    eu = us
    t = ucits.tenuti_in_europa(ucits.decisi(tenuti), eu)
    # deciso la sera del 6/1 (USA) → comprato alla chiusura europea del 7/1 → tenuto dall'8/1
    assert t.loc["2026-01-07", "SPY"] == 0 and t.loc["2026-01-08", "SPY"] == 1
    # deciso di uscire la sera del 9/1 → venduto in Europa il 12/1 (lunedì) → fuori dal 13/1 (fuori dalla serie)
    assert t.loc["2026-01-12", "SPY"] == 1


def test_confronta_stessi_prezzi_poca_differenza():
    giorni = pd.bdate_range("2015-01-01", periods=1500)
    rng = np.random.default_rng(3)
    p = pd.Series(100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(giorni))), index=giorni)
    sopra = (p > p.rolling(50).mean()).astype(float)
    tenuti = sopra.shift(1).to_frame("SPY")
    fx = pd.Series(1.1, index=giorni)
    esito = ucits.confronta(tenuti, p.to_frame("SPY"), p.to_frame("SXR8.DE"), {"SPY": "SXR8.DE"}, 5, 5, fx)
    assert esito["mappa"] == {"SPY": "SXR8.DE"}
    assert esito["usa"]["sedute"] > 1000 and esito["ucits"]["sharpe"] is not None
    assert abs(esito["scarto_sharpe"]) < 1.0
    # cambio fisso: in euro lo Sharpe USA non cambia
    assert esito["usa_eur"]["sharpe"] == pytest.approx(esito["usa"]["sharpe"])


def test_lista_unica_con_la_valuta():
    eq, val = ucits.carica_equivalenti()
    assert eq["IEF"][0] == "IDTM.L" and val["IDTM.L"] == "USD"   # IBTM a Londra è in sterline: non si usa
    assert eq["SPY"][0] == "CSPX.L" and "SXR8.DE" in eq["SPY"]
    assert ucits.valuta("IBTM.MI") == "EUR" and ucits.valuta("SPY") == "USD"
    assert all(eq.get(x) for x in ("TQQQ", "XLF", "XLU", "XLP"))


def test_diagnosi_coppia_trova_sedute_fermi_e_salti():
    import numpy as np
    from desk.ucits import diagnosi_coppia
    idx = pd.bdate_range("2020-01-01", periods=300)
    a = pd.Series(100 * np.cumprod(1 + np.random.default_rng(1).normal(0, 0.01, 300)), idx)
    b = a.copy()
    b.iloc[100] = b.iloc[99]          # prezzo fermo
    b.iloc[200:] = b.iloc[200:] * 1.3  # salto finto
    b = b.drop(idx[50])                # seduta mancante
    d = diagnosi_coppia(a, b)
    assert d["solo_a"] == 1 and d["solo_b"] == 0
    assert d["fermi_b"] >= 1
    assert str(idx[200].date()) in d["salti_b"]
    assert d["correlazione_settimanale"] > 0.5


def test_diagnosi_coppia_per_anno():
    from desk.ucits import diagnosi_coppia
    idx = pd.bdate_range("2020-01-01", "2021-12-31")
    a = pd.Series(range(100, 100 + len(idx)), idx, dtype=float)
    d = diagnosi_coppia(a, a * 2)
    assert set(d["per_anno"]) == {"2020", "2021"}
    assert d["per_anno"]["2020"][0] == d["per_anno"]["2020"][1]


def test_pulisci_esclude_e_taglia():
    from desk.ucits import pulisci
    idx = pd.bdate_range("2010-06-01", "2011-03-01")
    s = pd.Series(1.0, idx)
    assert pulisci("LQQ.PA", s) is None
    assert pulisci("SXR8.DE", s).index[0] >= pd.Timestamp("2011-01-01")
    assert len(pulisci("CSPX.L", s)) == len(s)


def test_il_paper_preferisce_la_quota_piccola(tmp_path):
    f = tmp_path / "eq.yaml"
    f.write_text("equivalenti:\n  SPY:\n    - {ticker: CSPX.L, valuta: USD}\n"
                 "    - {ticker: SPYL.DE, valuta: EUR, paper: true}\n  IEF:\n    - {ticker: IDTM.L, valuta: USD}\n")
    assert ucits.per_il_paper(f) == {"SPY": ["SPYL.DE", "CSPX.L"], "IEF": ["IDTM.L"]}
    eq, val = ucits.carica_equivalenti(f)
    assert eq["SPY"][0] == "CSPX.L" and val["SPYL.DE"] == "EUR"  # il confronto storico resta sulla quota in dollari


def test_la_mappa_vera_ha_una_quota_piccola_per_spy_e_i_settori():
    p = ucits.per_il_paper()
    assert p["SPY"][0] == "SPYL.DE"
    assert all(not p[s][0].startswith("ZPD") for s in ("XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"))


def test_rendimenti_non_perdono_la_seduta_dopo_una_festa_di_una_sola_borsa():
    g = pd.bdate_range("2024-01-01", periods=4)
    prezzi = pd.DataFrame({"A.L": [100.0, None, 110.0, 110.0], "B.DE": [50.0, 50.0, 50.0, 50.0]}, index=g)
    tenuti = pd.DataFrame({"A.L": [1.0] * 4, "B.DE": [0.0] * 4}, index=g)
    r = ucits.rendimenti(tenuti, prezzi, 0.0)
    assert (1 + r).prod() == pytest.approx(1.10)  # il +10% dopo la festa di Londra resta
