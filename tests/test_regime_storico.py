import json
import math
import random

import pytest

from desk import regime_storico as rs


def test_noto_a_usa_la_prima_uscita_solo_dopo_che_e_uscita():
    prima = [{"mese": "2020-01", "valore": 100.0, "uscita": "2020-02-14"},
             {"mese": "2020-02", "valore": 101.0, "uscita": "2020-03-13"}]
    attuale = [{"mese": "2020-01", "valore": 99.0}, {"mese": "2020-02", "valore": 98.0}]
    assert rs.noto_a(prima, attuale, "2020-01") == {}
    assert rs.noto_a(prima, attuale, "2020-02") == {"2020-01": 100.0}  # la prima uscita, non il valore riveduto


def test_noto_a_usa_la_riserva_ritardata_se_manca_la_prima_uscita_vera():
    prima = [{"mese": "1960-01", "valore": 50.0, "uscita": "1994-05-01"}]  # primo archivio, non un'uscita vera
    attuale = [{"mese": "1960-01", "valore": 51.0}, {"mese": "1960-02", "valore": 52.0}]
    assert rs.noto_a(prima, attuale, "1960-02") == {}
    assert rs.noto_a(prima, attuale, "1960-03") == {"1960-01": 51.0}


def test_la_chiave_non_compare_negli_errori(monkeypatch):
    def finto(url, timeout=None):
        raise rs.urllib.error.HTTPError(url, 403, "no", {}, None)
    monkeypatch.setattr(rs.urllib.request, "urlopen", finto)
    with pytest.raises(RuntimeError) as e:
        rs._http("https://x/?api_key=SEGRETO")
    assert "SEGRETO" not in str(e.value) and "403" in str(e.value)


def test_scarica_registra_gli_errori_senza_la_chiave():
    def http(url):
        raise RuntimeError("HTTP 500")
    d = rs.scarica("SEGRETO", http, yfinance=None)
    assert "SEGRETO" not in json.dumps(d)
    assert set(d["errori"]) >= {"INDPRO", "BAA", "GSPC"}


def test_newey_west_senza_ritardi_e_vicino_a_ols():
    random.seed(1)
    x = [float(i % 2) for i in range(400)]
    y = [0.5 * xi + random.gauss(0, 1) for xi in x]
    b, t = rs.newey_west(y, x, 0)
    assert abs(b - 0.5) < 0.3 and t > 2


def _serie_finte(mesi=900):
    elenco = rs._mesi("1950-01", rs._sposta("1950-01", mesi - 1))
    def piatta(base, passo):
        return [{"mese": m, "valore": base + passo * i} for i, m in enumerate(elenco)]
    def con_uscita(righe):
        return [{**r, "uscita": rs._sposta(r["mese"], 1) + "-15"} for r in righe]
    ip, un, cpi = piatta(50, 0.1), piatta(5, 0), piatta(30, 0.05)
    return {"serie": {"INDPRO": ip, "INDPRO_prima": con_uscita(ip), "UNRATE": un, "UNRATE_prima": con_uscita(un),
                      "CPIAUCSL": cpi, "CPIAUCSL_prima": con_uscita(cpi),
                      "BAA": piatta(6, 0), "GS10": piatta(4, 0), "TB3MS": piatta(3, 0), "FEDFUNDS": piatta(3, 0),
                      "GSPC": {m: 100 * 1.005 ** i for i, m in enumerate(elenco)}}}


def test_prova_su_dati_finti_calmi_non_passa_e_dice_solo_descrittivo():
    e = rs.prova(_serie_finte())
    assert e["mesi"] > 500 and e["quota_classi"]["calmo"] == 1.0
    assert e["verdetto"]["lettura"] == "solo descrittivo"
    assert "Regime macro" in rs.in_markdown(e)


def test_pilastri_vedono_la_curva_invertita():
    d = _serie_finte()
    d["serie"]["TB3MS"] = [{**r, "valore": 5.0} for r in d["serie"]["TB3MS"]]
    p = rs.pilastri(d["serie"], "1990-06")
    assert p["liquidita"] is True and p["punteggio"] >= 1


def test_verdetto_richiede_tutti_e_tre_i_criteri():
    base = {"tutto": {12: {"differenza_annua": -0.06, "t_nw": -2.5}},
            "prima_del_1990": {12: {"differenza_annua": -0.05}}, "dal_1990": {12: {"differenza_annua": -0.02}},
            "regola": {"regola": {"sharpe": 0.6, "drawdown": -0.3}, "compra_e_tieni": {"sharpe": 0.45, "drawdown": -0.5}}}
    assert rs.verdetto(base)["passa"]
    base["dal_1990"][12]["differenza_annua"] = 0.01
    assert not rs.verdetto(base)["passa"]


def test_prova_dice_cosa_manca():
    assert rs.prova({"serie": {}})["errore"].startswith("mancano")


def test_scarica_ripiega_su_yfinance():
    def http(url):
        raise RuntimeError("HTTP 429")
    d = rs.scarica("K", http, yfinance=lambda: {"2020-01": 1.0})
    assert d["serie"]["GSPC"] == {"2020-01": 1.0} and "GSPC" not in d["errori"]


def test_regola_salta_i_mesi_senza_prezzo():
    righe = [{"mese": rs._sposta("2000-01", i), "punteggio": i % 3} for i in range(40)]
    px = {rs._sposta("2000-01", i): 100.0 + i for i in range(5, 41)}
    tb = {rs._sposta("2000-01", i): 3.0 for i in range(41)}
    assert rs._regola(righe, px, tb)["mesi"] == 35


def test_un_mese_mancante_non_ferma_la_lettura():
    d = _serie_finte()
    for k in ("UNRATE", "UNRATE_prima"):
        d["serie"][k] = [r for r in d["serie"][k] if r["mese"] != "1990-03"]
    assert rs.pilastri(d["serie"], "1990-06") is not None
