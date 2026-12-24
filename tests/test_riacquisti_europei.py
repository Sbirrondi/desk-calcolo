import pandas as pd
import pytest

from desk import riacquisti_europei as re_

G = pd.bdate_range("2026-01-01", periods=40)


def _evento(**k):
    return {"nome": "Prova", "ticker": "XX.DE", "prezzo": 12.0, "inizio": str(G[5].date()), "scadenza": str(G[20].date()),
            "limite": 100, "precedenza": True, "quota_grandi": 0.1, **k}


def test_premio_pieno_con_costi_e_tasse():
    p = pd.Series(10.0, index=G)
    r = re_.esito(_evento(), p, "5_sedute_prima")
    assert r["fatto"] and r["azioni"] == 99            # 1.000 € meno la commissione, a 10,05 €
    lordo = 99 * 12.0 - (99 * 10.05 + 3.0)
    assert r["netto"] == pytest.approx(lordo * 0.74, abs=0.01)
    assert r["giorno"] == str(G[15].date())
    assert r["senza_precedenza"] < r["netto"]


def test_limite_di_cento_azioni_e_prima_seduta():
    p = pd.Series(2.0, index=G)
    r = re_.esito(_evento(prezzo=2.5), p, "prima_seduta")
    assert r["azioni"] == 100 and r["giorno"] == str(G[5].date())


def test_prezzo_alzato_dopo_l_acquisto_si_incassa_ma_non_si_conosce():
    p = pd.Series(10.5, index=G)
    e = _evento(prezzo=12.0, prezzo_iniziale=10.0, data_cambio_prezzo=str(G[10].date()))
    assert not re_.esito(e, p, "prima_seduta")["fatto"]          # quel giorno l'offerta era sotto il mercato
    assert re_.esito(e, p, "5_sedute_prima")["fatto"]


def test_offerta_ritirata_si_vende_dopo():
    p = pd.Series(10.0, index=G)
    p.iloc[21:] = 8.0
    r = re_.esito(_evento(ritirata=True), p, "5_sedute_prima")
    assert r["netto"] < -190


def test_verdetto_con_le_soglie_scritte_prima():
    riga = {"fatto": True, "netto": 40.0, "netto_ritenuta_persa": -200.0, "sp500": 3.0}
    assert re_.verdetto(re_.sintesi([riga] * 6)).startswith("eventi insufficienti: promettente")
    assert re_.verdetto(re_.sintesi([riga] * 16)) == "passa"
    assert re_.verdetto(re_.sintesi([riga] * 16 + [{**riga, "netto": -150.0}])) == "bocciata"


def test_eventi_del_file_con_fonte_e_date():
    for e in re_.carica():
        assert e["fonte"].startswith("http"), e["nome"]
        assert isinstance(e["precedenza"], bool), e["nome"]
        if e["precedenza"]:
            assert pd.Timestamp(e["inizio"]) < pd.Timestamp(e["scadenza"]), e["nome"]


def test_azioni_non_prese_si_vendono_solo_al_pagamento():
    p = pd.Series(10.0, index=G)
    p.iloc[25:] = 7.0                                            # crolla mentre le azioni consegnate sono bloccate
    e = _evento(pagamento=str(G[26].date()))
    presto = re_.esito(_evento(pagamento=str(G[21].date())), p, "prima_seduta")["senza_precedenza"]
    assert re_.esito(e, p, "prima_seduta")["senza_precedenza"] < presto - 200


def test_scadenza_prorogata_non_si_conosce_in_anticipo():
    p = pd.Series(10.0, index=G)
    r = re_.esito(_evento(scadenza_iniziale=str(G[14].date())), p, "5_sedute_prima")
    assert r["giorno"] == str(G[9].date())
    corta = re_.esito(_evento(scadenza_iniziale=str(G[8].date())), p, "5_sedute_prima")
    assert not corta["fatto"] and corta["motivo"] == "periodo iniziale più corto di 5 sedute"
