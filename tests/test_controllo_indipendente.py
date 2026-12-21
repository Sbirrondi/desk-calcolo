import json
import math

import numpy as np
import pandas as pd

from desk import controllo_indipendente as ci


def _prezzi(n=1500, seme=1, deriva=0.0004):
    rng = np.random.default_rng(seme)
    idx = pd.bdate_range("2005-01-03", periods=n)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(deriva, 0.01, n))), index=idx)


def test_rsi_wilder_valori_noti():
    c = pd.Series([10, 11, 12, 11, 13.0])
    r = ci.rsi_wilder(c, 2)
    assert math.isnan(r.iloc[1])
    assert r.iloc[2] == 100.0  # due rialzi, nessun ribasso
    # t=3: medie (1·1+0)/2=0,5 e (0·1+1)/2=0,5 → RSI 50
    assert abs(r.iloc[3] - 50.0) < 1e-12


def test_sopra_media_e_costi():
    c = pd.Series([1, 1, 1, 2, 3, 4.0], index=pd.bdate_range("2020-01-01", periods=6))
    spec = ci.Spec("x", "sopra_media", ["A"], {}, {"finestra": [3]}, 10)
    r = ci.rendimenti(spec, c.to_frame("A"), {"finestra": 3})
    # posizione 1 dal giorno dopo la prima chiusura sopra la media: il primo giorno paga 10 pb
    assert abs(r.iloc[1] - (3 / 2 - 1 - 0.001)) < 1e-12


def test_bassa_vol_sceglie_i_meno_volatili_e_tiene_i_pesi():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=200)
    c = pd.DataFrame({k: 100 * np.exp(np.cumsum(rng.normal(0, s, 200))) for k, s in
                      [("A", 0.001), ("B", 0.03), ("C", 0.002)]}, index=idx)
    w = ci.pesi_bassa_vol(c, 20, 2, 21)
    ultimo = w.iloc[-1]
    assert ultimo["A"] == 0.5 and ultimo["C"] == 0.5 and ultimo["B"] == 0
    assert w.dropna().sum(axis=1).round(9).eq(1).all()


def test_walk_forward_copre_quattro_blocchi_su_cinque():
    c = _prezzi().to_frame("SPY")
    spec = ci.Spec("x", "rsi", ["SPY"], {"periodo": 2, "filtro": 50}, {"entrata": [5, 10], "uscita": [70]}, 5)
    oos, scelte = ci.walk_forward(spec, c)
    assert len(scelte) == 4
    assert oos.index[0] == c.index[300] and oos.index[-1] == c.index[-1]


def test_dsr_scende_con_piu_tentativi():
    r = pd.Series(np.random.default_rng(3).normal(0.0006, 0.01, 3000))
    prove = [0.5, 0.8, 1.1, 0.2]
    a, b = ci.sharpe_deflazionato(r, 4, prove), ci.sharpe_deflazionato(r, 360, prove)
    assert 0 < b < a < 1


def test_confronta_segnala_scarti_grandi():
    nostro = {"scheda": "x", "sharpe": 0.60, "sharpe_deflazionato": 0.99, "dal": "a", "al": "b",
              "scelte": [{"parametri": {"f": 1}}]}
    motore = {"fuori_campione": {"sharpe": 0.52}, "sharpe_deflazionato": 0.99,
              "scelte_walk_forward": [{"parametri": {"f": 1}}]}
    c = ci.confronta(nostro, motore)
    assert c["scarto_grande"] and c["stesse_scelte"]
    motore["fuori_campione"]["sharpe"] = 0.58
    assert not ci.confronta(nostro, motore)["scarto_grande"]


def test_tentativi_del_desk(tmp_path):
    (tmp_path / "registro_varianti.json").write_text(json.dumps({"totale": 360}))
    assert ci.tentativi_del_desk(tmp_path) == 360
    assert ci.tentativi_del_desk(tmp_path / "no") is None


def test_apertura_uguale_a_chiusura_se_apre_alla_chiusura_di_ieri():
    c = _prezzi(400).to_frame("SPY")
    o = c.shift(1).bfill()  # apertura = chiusura di ieri: nessun salto notturno
    spec = ci.Spec("x", "sopra_media", ["SPY"], {}, {}, 10)
    a = ci.rendimenti(spec, c, {"finestra": 50})
    b = ci.rendimenti_apertura(spec, c, o, {"finestra": 50})
    assert abs(a.sum() - b.sum()) < 1e-9


def test_apertura_perde_il_salto_della_notte():
    idx = pd.bdate_range("2020-01-01", periods=6)
    c = pd.DataFrame({"A": [1, 1, 1, 2, 3, 3.0]}, index=idx)
    o = c.copy()  # il rialzo del giorno 4 avviene tutto nella notte
    spec = ci.Spec("x", "sopra_media", ["A"], {}, {}, 0)
    # segnale alla chiusura del giorno 3: alla chiusura si prende il +50% del giorno 4, all'apertura no
    assert abs(ci.rendimenti(spec, c, {"finestra": 2}).sum() - 0.5) < 1e-12
    assert ci.rendimenti_apertura(spec, c, o, {"finestra": 2}).sum() == 0


def test_momento_e_buchi():
    idx = pd.bdate_range("2020-01-01", periods=60)
    c = pd.DataFrame({"A": np.linspace(1, 2, 60), "B": np.linspace(2, 1, 60), "C": np.ones(60)}, index=idx)
    w = ci.pesi_momento(c, 20, 5, 1, 10)
    assert w.iloc[-1]["A"] == 1.0
    c.iloc[-2, 1] = np.nan
    assert ci.buchi_recenti(c) == {str(idx[-2].date()): ["B"]}
    senza = c.drop(index=idx[-3])
    assert ci.buchi_recenti(senza)[str(idx[-3].date())] == ["tutti"]


def test_aperture_a_zero_non_rompono_il_confronto():
    c = _prezzi(400).to_frame("A")
    o = c.shift(1).bfill()
    o.iloc[100:110] = 0.0
    spec = ci.Spec("x", "sopra_media", ["A"], {}, {}, 10)
    r = ci.confronta_entrata(spec, c, o, {"finestra": 50})
    assert math.isfinite(r["apertura"]["sharpe"]) and math.isfinite(r["apertura"]["rendimento_annuo"])
