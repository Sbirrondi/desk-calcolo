import pandas as pd

from desk import verifiche_backtest as vb


def test_salto_che_si_annulla_il_giorno_dopo_e_un_prezzo_sbagliato():
    giorni = pd.bdate_range("2020-01-01", periods=6)
    c = pd.DataFrame({"A": [100, 101, 130, 101, 102, 103], "B": [50, 51, 52, 53, 54, 55]}, index=giorni, dtype=float)
    salti = vb.salti_sospetti(c, soglia=0.15)
    assert salti == [{"simbolo": "A", "data": "2020-01-03", "salto": 0.2871, "dopo": -0.2231}]


def test_un_crollo_vero_che_non_rientra_non_e_sospetto():
    giorni = pd.bdate_range("2020-01-01", periods=5)
    c = pd.DataFrame({"A": [100, 100, 70, 69, 71]}, index=giorni, dtype=float)
    assert vb.salti_sospetti(c, soglia=0.15) == []


def test_universo_alla_data_d_inizio_sostituisce_solo_l_universo():
    blocco = {"universo": ["BTC-USD", "ETH-USD", "XRP-USD", "LTC-USD", "ADA-USD"], "regola": "tendenza",
              "parametri": {"vol_finestra": 60, "ribilancio": 5}, "prove": {"media": [50, 100, 200]},
              "direzione": "long", "costi_bps": 30, "dal": "2017-11-10"}
    nuovo = vb.con_universo(blocco, ["BTC-USD", "ETH-USD", "BCH-USD", "XRP-USD", "LTC-USD"])
    assert nuovo["universo"][2] == "BCH-USD" and nuovo["prove"] == blocco["prove"] and blocco["universo"][2] == "XRP-USD"


def test_sintesi_dice_se_il_vantaggio_resta():
    r = vb.sintesi({"fuori_campione": {"sharpe": 0.60, "max_drawdown": -0.50}, "compra_e_tieni_stesso_periodo":
                    {"sharpe": 0.68, "max_drawdown": -0.77}}, {"sharpe": 0.86})
    assert r["sharpe"] == 0.6 and r["confronto"] == 0.68 and r["scarto_dal_motore"] == -0.26
    assert r["regge"] is True  # Sharpe ≥ confronto − 0,1 e drawdown migliore: la regola del motore
