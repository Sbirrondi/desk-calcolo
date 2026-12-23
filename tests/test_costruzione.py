"""Regole di taglia: stesse idee per tutti, costi e tasse, tetto per scommessa comune, verdetto scritto prima."""
import numpy as np
import pandas as pd
import pytest

from desk import costruzione as c


@pytest.fixture(scope="module")
def mondo():
    rng = np.random.default_rng(3)
    giorni = pd.bdate_range("2000-01-03", periods=1300)
    n = len(giorni)
    spy, oil = rng.normal(.0003, .01, n), rng.normal(0, .02, n)
    r = {f"T{k}": spy + rng.normal(0, .01 if k < 30 else .03, n) - (.5 * oil if k < 12 else 0) for k in range(40)}
    C = pd.DataFrame({k: 50 * np.exp(np.cumsum(v)) for k, v in r.items()}, giorni)
    F = pd.DataFrame({"SPY": 100 * np.exp(np.cumsum(spy)), "CL=F": 50 * np.exp(np.cumsum(oil))}, giorni)
    iv = pd.DataFrame({"ticker": list(C), "company": list(C), "inizio": pd.Timestamp("1999-01-01"), "fine": pd.NaT, "riusato": False})
    iv["fine"] = pd.to_datetime(iv["fine"])
    return C, F, iv


def test_prepara_vede_il_petrolio_e_non_guarda_avanti(mondo):
    C, F, iv = mondo
    passi = c.prepara(C, F, iv)
    ultimo, legati = passi[-1]["versi"][:, 0], passi[-1]["nomi"] < 12
    assert (ultimo[legati] == -1).all() and np.abs(ultimo[~legati]).sum() <= 1
    taglio = passi[5]["i"]
    C2, F2 = C.copy(), F.copy()
    C2.iloc[taglio + 1:] *= 3
    F2.iloc[taglio + 1:] *= 3
    dopo = c.prepara(C2, F2, iv)[5]
    assert np.allclose(dopo["vol"], passi[5]["vol"]) and np.allclose(dopo["res"], passi[5]["res"])
    # la settimana in corso si chiude dopo: non entra nel conto
    assert (dopo["versi"] == passi[5]["versi"]).all()


def test_t_parziale_come_la_regressione():
    rng = np.random.default_rng(0)
    m, f, e = rng.normal(size=(3, 200))
    y = .5 * m + .3 * f + e
    X = np.column_stack([np.ones(200), m, f])
    b = np.linalg.solve(X.T @ X, X.T @ y)
    s2 = ((y - X @ b) ** 2).sum() / 197
    assert c.t_parziale(y[:, None], m, f)[0] == pytest.approx(b[2] / np.sqrt(s2 * np.linalg.inv(X.T @ X)[2, 2]))


def passo(i, nomi, vol, versi):
    v = np.zeros((len(nomi), len(c.FORZE)), dtype=np.int8)
    v[:, 0] = versi
    return {"i": i, "nomi": np.array(nomi), "vol": np.array(vol), "versi": v, "res": None}


def test_simula_costi_tasse_e_taglia_per_volatilita():
    P = np.full((300, 2), 100.0)
    P[1:, 0] = 200.0
    P[10:, 1] = 50.0
    P[20:, 1] = np.nan  # uscito dalla borsa: si chiude all'ultimo prezzo
    anni = np.full(300, 2020)
    passi, cand = [passo(0, [0, 1], [.25, .5], [0, 0])], [np.array([0, 1])]
    s = c.simula(P, anni, passi, cand, False, False)
    attesi = [1000 - 3 - .5 - 3 - 1.0, -500 - 3 - .5 - 3 - .25]
    assert sorted(s["idee"]) == pytest.approx(sorted(attesi)) and s["pnl"].sum() == pytest.approx(sum(attesi))
    assert s["tasse"][2020] == pytest.approx(.26 * sum(attesi)) and s["investito"][15] == 2000 and s["investito"][25] == 1000
    meta = c.simula(P, anni, passi, cand, True, False)
    assert meta["investito"][15] == 1500 and min(meta["idee"]) == pytest.approx(-250 - 3 - .25 - 3 - .125)


def test_tetto_salta_la_terza_sulla_stessa_forza():
    P = np.full((400, 4), 100.0)
    passi = [passo(0, [0, 1, 2, 3], [.2] * 4, [-1, -1, -1, 1]), passo(21, [0, 1, 2, 3], [.2] * 4, [-1, -1, -1, 1])]
    cand = [np.array([0, 1, 2, 3]), np.array([2, 3, 0, 1])]
    con = c.simula(P, np.full(400, 2020), passi, cand, False, True)
    assert con["saltate"] == 1 and con["investito"][30] == 3000
    assert c.simula(P, np.full(400, 2020), passi, cand, False, False)["investito"][30] == 4000


def test_prova_intera_e_verdetto(mondo):
    r = c.prova(*mondo, sequenze=3)
    assert set(r["scenari"]) == set(c.SCENARI) and set(r["verdetto"]) == {"volatilita", "tetto", "volatilita_e_tetto"}
    base = r["scenari"]["grappoli"]["uguale"]["periodi"]["tutto"]
    assert base["d_sharpe"] == 0 and base["perdita_massima"] <= 0
    assert r["scenari"]["grappoli"]["tetto"]["saltate"] > 0
    assert r["scenari"]["sparso"]["volatilita"]["periodi"]["tutto"]["investito"] < base["investito"]


def test_verdetto_chiede_tutti_e_due_gli_scenari():
    def tab(ds):
        p = {"d_sharpe": ds, "d_perdita_massima": .05, "d_rendimento": 0.0}
        return {r: {"periodi": {k: p for k in c.PERIODI}} for r in c.REGOLE}
    assert c.verdetto({"sparso": tab(.1), "grappoli": tab(.1)})["tetto"]["chiaramente_migliore"]
    assert not c.verdetto({"sparso": tab(.01), "grappoli": tab(.1)})["tetto"]["chiaramente_migliore"]
