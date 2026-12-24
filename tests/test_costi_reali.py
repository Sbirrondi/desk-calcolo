import json

import numpy as np
import pandas as pd

from desk import costi_reali as cr
from desk.portafogli import StrategiaMulti


def test_capitale_minimo_e_costo_effettivo():
    # 3 gambe su Xetra a 1,25 € con costo del backtest 15 pb: 833 € a gamba
    assert round(cr.capitale_minimo(3, 1.25, 15)) == 2500
    assert round(cr.costo_effettivo_bps(1000, 3, 1.25), 1) == 37.5


def test_sharpe_con_costo_interpola_e_segnala_l_estrapolazione():
    s, extra = cr.sharpe_con_costo(0.6, 0.5, 5, 7.5)
    assert abs(s - 0.55) < 1e-12 and not extra
    s, extra = cr.sharpe_con_costo(0.6, 0.5, 5, 20)
    assert abs(s - 0.3) < 1e-12 and extra


def test_gambe_e_mercato():
    m = StrategiaMulti(universo=["EXV1.DE", "EXV3.DE", "EXH1.DE"], regola="momento_relativo", parametri={"primi": 2})
    assert cr.gambe(m) == (2, "xetra")
    r = StrategiaMulti(universo=["SPY", "IEF", "fred:NFCI"], regola="regime_macro")
    assert cr.gambe(r) == (1, "usa")
    c = StrategiaMulti(universo=["BTC-USD", "ETH-USD"], regola="tendenza")
    assert cr.gambe(c)[1] is None


def test_listino_dalla_config():
    l = cr.listino({"costi_reali": {"cambio_eurusd": 1.0, "mercati": {"usa": {"scaglioni": 1.0}}}})
    assert l["cambio_eurusd"] == 1.0 and l["mercati"]["usa"]["scaglioni"] == 1.0
    assert l["mercati"]["usa"]["fisso"] == 1.0 and l["mercati"]["xetra"]["scaglioni"] == 2.19
    assert cr.minimo_eur(l, "usa") == 1.0


def test_stress_su_curve_finte():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2007-01-05", periods=900, freq="W-FRI")
    r = pd.DataFrame({k: rng.normal(0.002, s, len(idx)) for k, s in [("a", 0.01), ("b", 0.03), ("c", 0.02)]},
                     index=idx)
    mercato = pd.Series(rng.normal(0.001, 0.025, len(idx)), index=idx)
    s = cr.stress(r, mercato, {"a": 0.0005})
    assert set(s["senza"]) == {"a", "b", "c"} and abs(sum(s["quota_rischio"].values()) - 1) < 1e-6
    assert s["pesi_medi"]["a"] > s["pesi_medi"]["b"]  # il meno volatile pesa di più
    assert s["costi_doppi"]["sharpe"] <= s["portafoglio"]["sharpe"]
    v = s["volatilita_con_correlazione"]
    assert v["0.5"] < v["0.8"] < v["1.0"]
    assert any(c["crisi"] == "Lehman" for c in s["crisi"])


def test_costruisci_su_una_radice_finta(tmp_path):
    (tmp_path / "idee" / "strategie").mkdir(parents=True)
    (tmp_path / "dati" / "backtest" / "robustezza").mkdir(parents=True)
    (tmp_path / "dati" / "paper").mkdir(parents=True)
    (tmp_path / "idee" / "strategie" / "s.md").write_text(
        "# S\n```backtest\nticker: SPY\nregola: sopra_media\ncosti_bps: 5\n```\n", encoding="utf-8")
    (tmp_path / "dati" / "paper" / "registro.json").write_text(json.dumps(
        {"s": {"lega": "promosse", "stato": "attiva"}, "x": {"lega": "da_rivedere", "stato": "attiva"}}))
    (tmp_path / "dati" / "backtest" / "robustezza" / "s.json").write_text(json.dumps(
        {"sharpe_fuori_campione": 0.8, "sharpe_costi_doppi": 0.7, "costi_bps": 5, "costo_di_pareggio": {"bps": 50}}))
    (tmp_path / "dati" / "backtest" / "entrata_apertura.json").write_text(json.dumps({"confronti": [
        {"scheda": "s", "chiusura": {"sharpe": 0.8}, "apertura": {"sharpe": 0.7}, "scarto_sharpe": -0.1}]}))
    d = cr.costruisci(tmp_path)
    (s,) = d["strategie"]
    assert s["capitale_minimo"] == round(1 * 0.37 / 1.17 / 0.0005, -1)
    assert s["entrata"]["scarto"] == -0.1 and s["pareggio_bps"] == 50
    assert s["sharpe_reale"]["scaglioni"]["sharpe"] > s["sharpe_reale"]["fisso"]["sharpe"]
    assert d["rischio_pari"] is None


def test_tetti_per_strategia_e_famiglia():
    import pandas as pd

    from desk.costi_reali import applica_tetti

    w = pd.DataFrame([[0.45, 0.2, 0.15, 0.1, 0.1]], columns=["rsi2", "nasdaq", "regime", "europa", "cripto"])
    b = applica_tetti(w, tetto_strategia=0.25).iloc[0]
    assert abs(b.sum() - 1) < 1e-9 and b.max() <= 0.25 + 1e-9 and b["rsi2"] == 0.25
    fam = {"rsi2": "usa", "nasdaq": "usa", "regime": "usa", "europa": "eu", "cripto": "cripto"}
    c = applica_tetti(w, famiglie=fam, tetto_famiglia=0.5).iloc[0]
    assert abs(c.sum() - 1) < 1e-9 and abs(c[["rsi2", "nasdaq", "regime"]].sum() - 0.5) < 1e-9
    assert abs(c["rsi2"] / c["nasdaq"] - 0.45 / 0.2) < 1e-9  # proporzioni dentro la famiglia
    d = applica_tetti(w, tetto_strategia=0.25, famiglie=fam, tetto_famiglia=0.5).iloc[0]
    assert d.max() <= 0.25 + 1e-6 and d[["rsi2", "nasdaq", "regime"]].sum() <= 0.5 + 1e-6 and abs(d.sum() - 1) < 1e-6
