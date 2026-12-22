from desk import prova_caso_macro as pc
from desk.prob_barriere import probabilita

EG = {"ingresso": 0.8374, "stop": 0.8476, "obiettivo": 0.8170, "lato": "short", "vol_pct": 2.81, "sedute": 41}


def test_soglia_zero_uguale_a_prima_e_costi_abbassano():
    base = probabilita(0.8374, 0.8476, 0.8170, 2.81, 41)
    assert probabilita(0.8374, 0.8476, 0.8170, 2.81, 41, soglia=0.0) == base
    assert probabilita(0.8374, 0.8476, 0.8170, 2.81, 41, soglia=0.003)["p_successo"] < base["p_successo"]
    assert probabilita(0.8374, 0.8476, 0.8170, 2.81, 41, soglia=-0.003)["p_successo"] > base["p_successo"]


def test_carry_col_broker_contro_mette_in_osservazione():
    contro = pc.prova(EG, "fx (regole)", "spot", -1.56)
    assert contro["p_nostra"] < contro["p_caso"] and not contro["passa"] and contro["punti"] == 0
    a_favore = pc.prova(EG, "fx (regole)", "spot", 1.55)
    assert a_favore["vantaggio"] >= 0.03 and a_favore["passa"]


def test_punti_solo_con_storia_sufficiente():
    pag = {"famiglie": {"fx (regole)": {"chiuse": 25, "successi": 15, "successi_attesi_caso": 12.0}}}
    t = pc.prova(EG, "fx (regole)", "spot", -1.56, pagella=pag)
    assert t["punti"] == 12 and "15 successi su 25" in t["punti_perche"]
    poca = {"famiglie": {"fx (regole)": {"chiuse": 3, "successi": 3, "successi_attesi_caso": 1.0}}}
    assert pc.prova(EG, "fx (regole)", "spot", -1.56, pagella=poca)["punti"] == 0


def test_applica_usa_il_conto_ue_e_scrive_lo_stato():
    i = dict(EG, carry_idea_pp=1.55, ue={"realizzabile": True, "tipo": "spot", "carry_broker_pp": -1.56})
    j = dict(EG, carry_idea_pp=1.55)
    pc.applica([i, j], "fx (regole)", "spot", lambda x: x.get("carry_idea_pp"))
    assert i["stato"] == "in osservazione" and i["prova_caso"]["carry_pp"] == -1.56
    assert j["stato"] == "proposta"
    assert "in osservazione" in pc.breve(i) and pc.breve(j) == ""
    assert "**in osservazione**" in pc.riga(i) and "passa." in pc.riga(j)
    senza = {"ingresso": 1, "stop": 2, "obiettivo": 0.5, "lato": "short"}  # niente volatilità: niente prova
    pc.applica([senza], "fx (regole)", "spot", lambda x: None)
    assert "prova_caso" not in senza
