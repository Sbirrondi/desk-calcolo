import numpy as np
import pandas as pd
import pytest

from desk import leva_put as lp

G = pd.bdate_range("2000-01-03", periods=600)


def test_leva_raddoppia_e_paga_il_finanziamento():
    r = pd.Series(0.01, index=G[:3])
    t = pd.Series(0.0252, index=G[:3])
    r2 = lp.rendimento_leva(r, t, spread=0.0, ter=0.0)
    assert r2.iloc[0] == pytest.approx(0.02 - 0.0001)


def test_tendenza_con_banda_non_cambia_stato_dentro_la_banda():
    p = pd.Series(np.r_[np.full(200, 100.0), [103.0, 100.5, 98.0]], index=G[:203])
    s = lp.tendenza(p)
    assert list(s.iloc[-3:]) == [True, True, False]


def test_vol_bassa():
    rng = np.random.default_rng(0)
    r = pd.Series(np.r_[rng.normal(0, 0.003, 40), rng.normal(0, 0.03, 40)], index=G[:80])
    v = lp.vol_bassa(r)
    assert v.iloc[30] and not v.iloc[79]


def test_simula_leva_cambia_con_due_giorni_di_ritardo_e_tassa_il_guadagno():
    r1 = pd.Series(0.01, index=G[:10])
    r2 = pd.Series(0.02, index=G[:10])
    acc = pd.Series([False] * 3 + [True] * 7, index=G[:10])
    e = lp.simula_leva(r1, r2, acc, capitale=1000, ordine=1.0, scarto=0.0)
    assert e.ordini == 2  # vende l'1x e compra il 2x
    v4 = 1000 * 1.01 ** 5  # giorni 0-4 a 1x, il 2x parte dal giorno 5
    assert e.tasse == pytest.approx(0.26 * (v4 - 1000))
    attesa = (v4 - e.tasse - 2) * 1.02 ** 5
    assert e.valore.iloc[-1] == pytest.approx(attesa)
    assert e.finale_dopo_tasse < e.valore.iloc[-1]


def test_spento_in_liquidita_non_rende():
    r1 = pd.Series(0.01, index=G[:6])
    e = lp.simula_leva(r1, r1 * 2, pd.Series(False, index=G[:6]), spento="liquidita", capitale=1000)
    assert e.valore.iloc[-1] == 1000 and e.ordini == 0


def test_pari_rischio_scala_alla_volatilita():
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0.0004, 0.01, 600), index=G)
    e = lp.pari_rischio(r, 0.5 * r.std() * np.sqrt(252), pd.Series(0.0, index=G))
    assert e.cambi[0] == pytest.approx(0.5)
    assert e.valore.pct_change().std() == pytest.approx(0.5 * r.std(), rel=0.05)


def test_put_tassata_ogni_anno_con_riporto():
    idx = pd.bdate_range("2020-01-01", "2021-12-31")
    r = pd.Series(np.where(idx.year == 2020, -0.0004, 0.0008), index=idx)
    e = lp.simula_put(r, capitale=1000, costo=0.0)
    v20 = 1000 * (1 - 0.0004) ** (idx.year == 2020).sum()
    guad21 = e.valore.iloc[-1] - v20
    assert e.tasse == pytest.approx(0.26 * (guad21 - (1000 - v20)))


def test_verdetto_distingue_chi_vince_solo_perche_rischia_di_piu():
    s = {"sharpe": 0.6, "max_drawdown": -0.6, "rendimento_annuo_dopo_tasse": 0.12}
    spy = {"sharpe": 0.55, "max_drawdown": -0.55, "rendimento_annuo_dopo_tasse": 0.08}
    assert lp.verdetto(s, spy, {"rendimento_annuo_dopo_tasse": 0.13})["esito"] == "vince solo perché rischia di più"
    s2 = s | {"max_drawdown": -0.4}
    assert lp.verdetto(s2, spy, {"rendimento_annuo_dopo_tasse": 0.10})["esito"] == "promossa"


def test_misure_in_euro():
    v = pd.Series([100.0, 120.0, 90.0], index=G[:3])
    fx = pd.Series([1.0, 1.0, 1.0], index=G[:3])
    m = lp.misure(lp.Esito(v, finale_dopo_tasse=90.0), 100.0, fx)
    assert m["max_drawdown_eur_pct"] == pytest.approx(-0.25)
    assert m["perdita_massima_eur_per_10000"] == 3000  # da 12.000 a 9.000


def test_scomponi_scarto_misura_i_giorni_persi():
    idx = pd.bdate_range("2020-01-01", periods=300)
    p = pd.Series(100 * 1.001 ** np.arange(300), index=idx)
    usa = idx[::2]  # metà dei giorni non sono sedute USA
    m = pd.Series(0.0, index=idx)
    s = lp.scomponi_scarto(p, m, usa)
    assert s["vero_dagli_estremi"] > s["vero_solo_giorni_usa"] > 0 and s["modello"] == 0


def test_dividendo_annuo():
    idx = pd.date_range("2020-01-01", "2022-01-01", freq="D")
    grezzo = pd.Series(100.0, index=idx)
    rett = pd.Series(np.linspace(100, 104.04, len(idx)), index=idx)
    assert lp.dividendo_annuo(grezzo, rett) == pytest.approx(0.02, abs=1e-3)
