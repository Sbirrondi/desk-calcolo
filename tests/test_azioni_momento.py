import numpy as np
import pandas as pd
import pytest

from desk import azioni_momento as am


def _iv():
    return am.intervalli(pd.DataFrame({
        "ticker": ["AAA", "BBB", "CCC", "CCC"], "company": ["A", "B", "Vecchia C", "Nuova C"],
        "start_date": ["2000-01-03", "2000-01-03", "2000-01-03", "2010-01-04"],
        "end_date": [None, "2005-01-03", "2003-01-02", None]}))


def test_membri_di_allora_e_simbolo_riusato_senza_prezzo_valido():
    iv = _iv()
    assert am.membri_al(iv, pd.Timestamp("2001-06-01")) == ["AAA", "BBB"]  # CCC 2000-03 era un'altra società
    assert am.membri_al(iv, pd.Timestamp("2001-06-01"), con_prezzo_valido=False) == ["AAA", "BBB", "CCC"]
    assert am.membri_al(iv, pd.Timestamp("2005-01-03")) == ["AAA"]  # la data di fine è esclusa
    assert am.membri_al(iv, pd.Timestamp("2012-01-02")) == ["AAA", "CCC"]


def test_classifica_salta_l_ultimo_mese_e_il_difensivo_tiene_i_meno_volatili():
    g = pd.bdate_range("2000-01-03", periods=300)
    rng = np.random.default_rng(0)
    P = pd.DataFrame({"LENTO": np.linspace(100, 150, 300), "VELOCE": np.linspace(100, 200, 300),
                      "MATTO": 100 * np.cumprod(1 + rng.normal(0.004, 0.05, 300))}, index=g)
    p = am.Parametri(primi=1)
    r = am.classifica(P, 299, list(P.columns), p)
    assert set(r) == {"LENTO", "VELOCE", "MATTO"}
    d = am.classifica(P, 299, list(P.columns), am.Parametri(primi=1, difensivo=True))
    assert "MATTO" not in d and d[0] == "VELOCE"


def test_tasse_con_minusvalenze_riportate_per_quattro_anni():
    t, r = am._tassa_anno(-100.0, [], 2020)
    assert t == 0 and r == [(2020, 100.0)]
    t, r = am._tassa_anno(300.0, r, 2022)
    assert t == pytest.approx(0.26 * 200) and r == []
    t, r = am._tassa_anno(100.0, [(2015, 50.0)], 2020)  # oltre 4 anni il riporto scade
    assert t == pytest.approx(26.0)


def test_simulazione_compra_i_migliori_paga_commissioni_ed_esce_col_filtro():
    g = pd.bdate_range("2000-01-03", periods=600)
    P = pd.DataFrame({"AAA": np.linspace(100, 300, 600), "BBB": np.linspace(100, 110, 600)}, index=g)
    iv = am.intervalli(pd.DataFrame({"ticker": ["AAA", "BBB"], "company": ["A", "B"],
                                     "start_date": ["2000-01-03"] * 2, "end_date": [None, None]}))
    spy = pd.Series(np.linspace(100, 200, 600), index=g)
    e = am.simula(P, iv, spy, am.Parametri(primi=1, posizione=1000, commissione=1.0, scarto_bps=0))
    assert e.ordini == 1 and e.commissioni == 1.0 and e.titoli_medi > 0  # compra AAA e lo tiene
    assert e.valore.iloc[-1] > 1000 and e.finale_dopo_tasse < e.valore.iloc[-1]
    giu = pd.Series(np.linspace(200, 100, 600), index=g)  # SPY sotto la media: niente acquisti
    assert am.simula(P, iv, giu, am.Parametri(primi=1, posizione=1000)).ordini == 0


def test_valuta_usa_la_regola_e_il_confronto_dopo_tasse():
    s = {"sharpe": 0.80, "max_drawdown": -0.34, "rendimento_annuo_dopo_tasse": 0.10}
    assert am.valuta({"sharpe": 0.75, "max_drawdown": -0.25, "rendimento_annuo_dopo_tasse": 0.11}, s)["promossa"]
    v = am.valuta({"sharpe": 0.75, "max_drawdown": -0.25, "rendimento_annuo_dopo_tasse": 0.09}, s)
    assert v["regola_13_12"] and not v["batte_spy_dopo_tasse"] and not v["promossa"]
