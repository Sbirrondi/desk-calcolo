import pandas as pd
import pytest

from desk import uscite_sp500 as us

G = pd.bdate_range("2020-01-01", periods=100)


def test_uscite_tolgono_cambi_di_simbolo_e_simboli_riusati():
    df = pd.DataFrame([
        {"ticker": "AAA", "company": "Alfa", "start_date": "2000-01-01", "end_date": "2020-03-02"},
        {"ticker": "BBB", "company": "Beta", "start_date": "2000-01-01", "end_date": "2020-03-02"},
        {"ticker": "BBX", "company": "Beta", "start_date": "2020-03-02", "end_date": None},
        {"ticker": "CCC", "company": "Gamma vecchia", "start_date": "2000-01-01", "end_date": "2010-01-04"},
        {"ticker": "CCC", "company": "Gamma nuova", "start_date": "2015-01-02", "end_date": None},
    ])
    u = us.uscite(df)
    assert list(u["ticker"]) == ["AAA"]


def test_esito_compra_all_ultima_seduta_dentro_e_sottrae_spy_e_costi():
    p = pd.Series(10.0, index=G)
    p.iloc[50:] = 11.0
    spy = pd.Series(100.0, index=G)
    spy.iloc[50:] = 102.0
    e = us.esito(p, spy, G[41], 20)          # fuori dal giorno 41: si compra alla chiusura del 40
    assert e["giorno"] == str(G[40].date())
    assert e["eccesso"] == pytest.approx(0.10 - 0.02 - us.COSTO, abs=1e-5)


def test_esito_senza_prezzi_dopo_e_escluso():
    p = pd.Series(10.0, index=G[:45])
    assert us.esito(p, pd.Series(100.0, index=G), G[41], 20) is None


def test_sintesi_raggruppa_per_giorno_e_chiede_50_eventi():
    righe = [{"giorno": f"2020-01-{1 + i % 28:02d}", "eccesso": 0.01 + 0.001 * (i % 5)} for i in range(60)]
    s = us.sintesi(righe)
    assert s["eventi"] == 60 and s["giorni"] == 28 and s["verdetto"] == "passa"
    assert us.sintesi(righe[:30])["verdetto"] == "eventi insufficienti"
    neg = [dict(r, eccesso=-r["eccesso"]) for r in righe]
    assert us.sintesi(neg)["verdetto"] == "bocciata"
