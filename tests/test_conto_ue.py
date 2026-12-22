"""Dimensione e carry delle idee a regole su un conto IBKR UE (22/12/2026): nessuna rete."""

from desk import conto_ue as cu

CONTO = {"capitale_eur": 15000, "leva_max": 2.0, "spread_prestito_pp": 1.5, "spread_deposito_pp": 0.5,
         "soglie_senza_interessi": {"EUR": 10000, "GBP": 8000},
         "strumenti": {"EURUSD=X": [{"nome": "M6E", "tipo": "future", "unita": 12500}],
                       "EURGBP=X": [{"nome": "spot EUR.GBP", "tipo": "spot"}],
                       "GC=F": [{"nome": "MGC", "tipo": "future", "unita": 10}, {"nome": "1OZ", "tipo": "future", "unita": 1}],
                       "SI=F": [{"nome": "SIL", "tipo": "future", "unita": 1000},
                                {"nome": "ETC argento", "tipo": "etc", "solo_long": True}]}}


def test_future_limitato_dalla_leva_e_contratti_interi():
    d = cu.dimensiona({"ticker": "EURUSD=X", "lato": "long", "ingresso": 1.0670, "stop": 1.0590}, CONTO, 500, 1.07)
    # 5 contratti starebbero nel tetto per idea ma valgono 62.500 €: la leva 2× ne lascia 2
    assert d["quantita"] == 2 and d["leva"] <= 2 and 180 < d["perdita_stop_eur"] < 190


def test_si_passa_al_contratto_piu_piccolo_o_all_etc():
    d = cu.dimensiona({"ticker": "GC=F", "lato": "short", "ingresso": 3634.6, "stop": 4045.31}, CONTO, 500, 1.07)
    assert d["strumento"] == "1OZ" and d["quantita"] == 1 and "MGC" in d["scartati"][0]
    d = cu.dimensiona({"ticker": "SI=F", "lato": "long", "ingresso": 42.27, "stop": 33.7}, CONTO, 500, 1.07)
    assert d["tipo"] == "etc" and d["perdita_stop_eur"] <= 500
    d = cu.dimensiona({"ticker": "SI=F", "lato": "short", "ingresso": 42.27, "stop": 50.8}, CONTO, 500, 1.07)
    assert d["realizzabile"] is False and "solo long" in d["motivo"]


def test_spot_tetto_di_leva_e_carry_col_broker():
    quadro = {"GBP": {"coppia": "EURGBP", "valore": 0.8374, "tasso_eur": {"valore": 2.45}, "tasso_valuta": {"valore": 4.0}}}
    i = {"ticker": "EURGBP=X", "coppia": "EURGBP", "lato": "short", "ingresso": 0.8374, "stop": 0.8476,
         "nozionale_eur": 41000.0}
    cu.arricchisci([i], CONTO, 500, 1.07, quadro, 60)
    u = i["ue"]
    assert i["nozionale_eur"] == 30000 and u["leva"] == 2.0 and u["perdita_stop_eur"] < 400
    assert u["carry_benchmark_pp"] == 1.55 and u["carry_broker_pp"] < 0 and u["mantenimento_eur"] < 0
    assert any("tariffe del broker" in a for a in u["avvisi"]) and "spot EUR.GBP" in i["strumento_ue"]


def test_senza_conto_le_idee_non_cambiano():
    i = {"ticker": "EURGBP=X", "lato": "short", "ingresso": 0.8374, "stop": 0.8476, "nozionale_eur": 41000.0}
    assert cu.arricchisci([dict(i)], None, 500, 1.07) == [i]
