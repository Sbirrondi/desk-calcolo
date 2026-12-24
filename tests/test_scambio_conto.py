"""Scambio di una posizione guardando il conto intero: soglia, tasse, titoli spariti, controlli alla pari."""
import numpy as np
import pandas as pd
import pytest

from desk import scambio_conto as sc


@pytest.fixture(scope="module")
def mondo():
    rng = np.random.default_rng(1)
    n, t = 1700, 70
    g = pd.bdate_range("2001-01-01", periods=n)
    m = rng.normal(0.0003, 0.01, n)
    vol = np.linspace(0.005, 0.04, t)
    R = m[:, None] * np.linspace(0.6, 1.6, t) + rng.normal(0, 1, (n, t)) * vol
    C = pd.DataFrame(100 * np.exp(np.cumsum(R, 0)), index=g, columns=[f"T{k:02d}" for k in range(t)])
    iv = pd.DataFrame({"ticker": C.columns, "company": C.columns, "inizio": pd.Timestamp("1990-01-01"), "fine": pd.NaT, "riusato": False})
    spy, tasso = pd.Series(100 * np.exp(np.cumsum(m)), g), pd.Series(0.03, g)
    return C, spy, tasso, iv


def test_mai_scambiare_e_compra_e_tieni_con_tasse(mondo):
    C, spy, _, _ = mondo
    P = np.column_stack([C.to_numpy(), spy.to_numpy()])
    r = sc.simula(P, {}, 600, np.arange(8), {}, "mai")
    lordo = 1250 * (P[600 + sc.DURATA, :8] / P[600, :8]).sum()
    uscita = 8 * 3 + 0.0005 * lordo
    assert r["finale"] * 10_000 == pytest.approx(lordo - uscita - 0.26 * max(0, lordo - uscita - 10_000)) and r["scambi"] == []


def test_la_regola_vende_i_volatili_e_rispetta_la_soglia(mondo, monkeypatch):
    C, spy, tasso, iv = mondo
    p = next(iter(sc.prepara(C, spy, tasso, iv).values()))
    agitati, calmi, v = np.arange(62, 70), np.arange(6), np.full(8, 1250.0)
    a, b = sc.migliore(p, agitati, v, v, 0.0, calmi)
    assert b in calmi and p["vol"][agitati[a]] > p["vol"][b]
    monkeypatch.setattr(sc, "MULTIPLO", 1000.0)
    assert sc.migliore(p, agitati, v, v, 0.0, calmi) is None


def test_costi_e_tassa_solo_sul_guadagno_oltre_i_riporti():
    costi, tassa = sc.costo_scambio(1000.0, 500.0, 100.0)
    assert costi == pytest.approx(7.0) and tassa == pytest.approx(0.26 * (1000 - 3.5 - 600))
    assert sc.costo_scambio(1000.0, 1200.0, 0.0)[1] == 0


def test_un_titolo_che_sparisce_passa_all_indice(mondo):
    C, spy, _, _ = mondo
    P = np.column_stack([C.to_numpy(), spy.to_numpy()])
    P[700:, 0] = np.nan
    r = sc.simula(P, {}, 600, np.zeros(8, dtype=int), {}, "mai")
    lordo = 10_000 * P[699, 0] / P[600, 0] * P[600 + sc.DURATA, -1] / P[699, -1]
    netto = lordo * 0.9995 - 24
    assert r["finale"] * 10_000 == pytest.approx(netto - 0.26 * max(0, netto - 10_000))


def test_niente_futuro(mondo):
    C, spy, tasso, iv = mondo
    a = sc.prepara(C, spy, tasso, iv)
    i = list(a)[2]
    D, s = C.copy(), spy.copy()
    D.iloc[i + 1:] *= 3
    s.iloc[i + 1:] *= 0.5
    b = sc.prepara(D, s, tasso, iv)[i]
    assert np.allclose(a[i]["mu"], b["mu"]) and np.allclose(a[i]["vol"], b["vol"])


def test_prova_intera_e_controlli_con_gli_stessi_scambi(mondo):
    r = sc.prova(*mondo, conti=4)
    t = r["tipi"]["concentrato"]["modi"]
    assert t["mai"]["scambi"] == 0 and t["regola"]["scambi"] > 1 and t["caso"]["scambi"] <= t["regola"]["scambi"]
    assert t["regola"]["vol"] < t["mai"]["vol"] and set(r["verdetto"]) == {"crescita_t2", "tre_periodi", "media", "batte_il_caso", "passa"}
