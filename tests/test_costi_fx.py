"""Carry dei benchmark contro carry del broker (desk/costi_fx.py)."""
from desk import costi_fx as cf

COPPIE = {
    "USD": {"coppia": "EURUSD", "valore": 1.07, "vol_3m": 5.3,
            "tasso_eur": {"valore": 2.45}, "tasso_valuta": {"valore": 4.18}},
    "CHF": {"coppia": "EURCHF", "valore": 0.93, "vol_3m": 6.0,
            "tasso_eur": {"valore": 2.45}, "tasso_valuta": {"valore": 0.0}},
    "GBP": {"coppia": "EURGBP", "valore": 0.84, "vol_3m": 2.8,
            "tasso_eur": {"valore": 2.45}, "tasso_valuta": {"valore": 4.0}},
}


def test_carry_broker_toglie_gli_spread():
    p = cf.PREDEFINITI
    # euro corto contro sterlina: benchmark +1,55, col broker 3,5 − 3,95 = −0,45
    assert cf.carry_broker_pp(-1, 2.45, 4.0, p) == -0.45
    # euro lungo contro franco: 1,95 − 1,5 = +0,45
    assert cf.carry_broker_pp(1, 2.45, 0.0, p) == 0.45
    # deposito mai sotto zero
    assert cf.carry_broker_pp(-1, 2.45, 0.2, p) == round(0 - 3.95, 2)


def test_tabella_segna_le_direzioni_perse():
    righe = cf.tabella(COPPIE)
    assert len(righe) == 6
    usd_lungo = next(r for r in righe if r["valuta"] == "USD" and r["verso"] == 1)
    assert [o["sedute"] for o in usd_lungo["orizzonti"]] == [21, 63, 126]
    assert all(o["persa_spot"] for o in usd_lungo["orizzonti"])
    assert usd_lungo["future"] == "M6E"
    # col benchmark il carry contro pesa meno che col broker
    o3 = usd_lungo["orizzonti"][1]
    assert o3["costo_future_pct"] < o3["costo_spot_pct"] and o3["future_conviene"]
    # euro corto contro sterlina: a pronti perso, col future no (carry a favore)
    gbp = next(r for r in righe if r["valuta"] == "GBP" and r["verso"] == -1)
    assert gbp["orizzonti"][1]["persa_spot"] and not gbp["orizzonti"][1]["persa_future"]
    assert gbp["future"] == "M6E + M6B"
    # euro lungo contro franco: carry a favore anche col broker
    chf = next(r for r in righe if r["valuta"] == "CHF" and r["verso"] == 1)
    assert not any(o["persa_spot"] for o in chf["orizzonti"])


def test_controllo_idea_e_markdown():
    k = cf.controllo_idea(COPPIE["GBP"], "GBP", -1, 41)
    assert k["persa_spot"] and not k["persa_future"] and k["carry_broker_pp"] == -0.45
    assert cf.controllo_idea({"valore": 1.0}, "USD", 1, 41) is None
    md = "\n".join(cf.in_markdown(cf.tabella(COPPIE)))
    assert "Carry dei benchmark contro carry del broker" in md and "**persa**" in md
    assert cf.in_markdown([]) == []


def test_filtra_carry_nell_agente():
    from desk import agente_fx as fx
    idee = [{"coppia": "EURUSD", "lato": "long", "tipo": "inversione", "sedute": 41},
            {"coppia": "EURGBP", "lato": "short", "tipo": "tendenza con carry", "sedute": 41},
            {"coppia": "EURCHF", "lato": "long", "tipo": "inversione", "sedute": 41}]
    tenute, scartate = fx.filtra_carry(idee, COPPIE, {})
    # EURUSD lungo: perso sia a pronti sia col future → scartato
    assert [x["coppia"] for x in scartate] == ["EURUSD"]
    assert "carry contro" in scartate[0]["motivo"]
    gbp = next(i for i in tenute if i["coppia"] == "EURGBP")
    assert "micro future M6E + M6B" in fx.breve_carry(gbp)
    assert fx.breve_carry(next(i for i in tenute if i["coppia"] == "EURCHF")) == ""


def test_pacchetto_minimo_e_perdite():
    usd = cf.pacchetto("USD", COPPIE)
    assert usd["contratti"] == {"M6E": 1} and usd["nozionale_eur"] == 12500 and usd["residuo_eur"] == 0
    # 2 ATR = 2 × 1,6 × 5,3/√252 ≈ 1,07% di 12.500 €
    assert 125 <= usd["perdita_2atr_eur"] <= 140
    assert usd["margine_eur"] == round(231 * 1.1 / 1.07)
    gbp = cf.pacchetto("GBP", COPPIE)
    assert gbp["contratti"] == {"M6E": 1, "M6B": 2} and gbp["residuo_eur"] > 0  # 12.500 £ > 12.500 € × 0,84
    assert gbp["testo"] == "1 M6E + 2 M6B"
    assert cf.pacchetto("GBP", {"GBP": COPPIE["GBP"]}) is None  # serve euro/dollaro
    assert len(cf.tabella_future(COPPIE)) == 3


def test_segna_limiti_lascia_in_osservazione():
    righe = cf.tabella_future(COPPIE)
    idea = {"coppia": "EURGBP", "lato": "short", "stop_pct": 2.0, "stato": "da vagliare",
            "controllo_carry": cf.controllo_idea(COPPIE["GBP"], "GBP", -1, 41)}
    esito = {"future_rischio": righe, "idee": [idea]}
    assert cf.segna_limiti(esito, [50, 400], 200)
    gbp = next(r for r in righe if r["valuta"] == "GBP")
    assert gbp["sopra"] == [50] and "sopra_stop" in gbp
    # 12.500 € × 2% + pezzo non pareggiato > 200 → niente future
    assert idea["stato"] == "in osservazione" and idea["future_troppo_grande"]["pacchetto"] == "1 M6E + 2 M6B"
    from desk import agente_fx as fx
    assert "niente future" in fx.breve_carry(idea)
    assert not cf.segna_limiti(esito, [50, 400], 200)  # seconda volta non cambia nulla
    md = "\n".join(cf.in_markdown_future(righe))
    assert "Sopra le soglie" in md and "1 M6E + 2 M6B" in md
    # nel pubblico (nessuna soglia, nessun tetto) niente colonna e nessuna idea toccata
    idea2 = {**idea, "stato": "da vagliare"}
    idea2.pop("future_troppo_grande")
    cf.segna_limiti({"future_rischio": cf.tabella_future(COPPIE), "idee": [idea2]}, [], None)
    assert idea2["stato"] == "da vagliare"
