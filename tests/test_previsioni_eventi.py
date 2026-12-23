import json
from datetime import date

import pytest

from desk import previsioni_eventi as pe

RADICE = __import__("pathlib").Path(__file__).resolve().parents[1]


def _p(**k):
    base = {"id": "x", "evento": "CPI", "data_evento": date(2027, 1, 13), "serie": "CPILFESL",
            "osservazione": "2026-12-01", "precedente": "2026-11-01", "misura": "variazione_pct", "decimali": 1,
            "confronto": ">=", "soglia": 0.3, "p_desk": 0.5, "p_caso": 0.4, "motivo": "calibrazione",
            "scritta": date(2026, 12, 23), "perche": "prova"}
    return pe.valida(base | k)


def test_registro_valido():
    assert len(pe.carica(RADICE / "config" / "previsioni_eventi.yaml")) >= 5


def test_scritta_dopo_l_evento_e_rifiutata():
    with pytest.raises(ValueError):
        _p(scritta=date(2027, 1, 14))


def test_esito_con_arrotondamento_ufficiale():
    v = {"2026-11-01": 300.0, "2026-12-01": 300.0 * 1.00251}  # +0,251% → 0,3
    assert pe.esito(_p(), v) == {"valore": 0.3, "esito": 1}
    assert pe.esito(_p(), {"2026-11-01": 300.0}) is None


def test_frequenza_della_condizione():
    storia = {f"20{24 + i // 12}-{i % 12 + 1:02d}-01": 100 * 1.003 ** i * (1.001 if i % 2 else 1) for i in range(30)}
    f = pe.frequenza(_p(), storia)
    assert 0.3 < f < 0.7


def test_giudica_legge_la_prima_uscita_e_non_ripete():
    urls = []
    oss = [{"date": "2026-11-01", "value": "300"}, {"date": "2026-12-01", "value": "300.6"}]

    def http(u):
        urls.append(u)
        if "output_type=4" in u:
            return json.dumps({"observations": [dict(o, realtime_start="2027-01-13") for o in oss]})
        return json.dumps({"observations": oss})
    g = pe.giudica([_p()], "K", date(2027, 1, 14), http)
    assert g["esiti"][0]["esito"] == 0 and g["esiti"][0]["letto_il"] == "2027-01-13"
    assert "realtime_start=2027-01-13&realtime_end=2027-01-13" in urls[1]
    assert pe.giudica([_p()], "K", date(2027, 1, 20), http, prima=g)["esiti"] == g["esiti"] and len(urls) == 2
    assert pe.giudica([_p()], "K", date(2027, 1, 13), http)["esiti"] == []


def test_uscito_prima_della_previsione_non_vale():
    def http(u):
        return json.dumps({"observations": [{"date": "2026-12-01", "value": "1", "realtime_start": "2026-12-20"}]})
    g = pe.giudica([_p()], "K", date(2027, 1, 14), http)
    assert g["esiti"] == [] and "non vale" in g["errori"]["x"]


def test_la_chiave_non_esce_negli_errori(monkeypatch):
    def rotto(u, timeout=None):
        raise pe.urllib.error.HTTPError(u, 500, "x", {}, None)
    monkeypatch.setattr(pe.urllib.request, "urlopen", rotto)
    g = pe.giudica([_p()], "SEGRETO", date(2027, 1, 14))
    assert "SEGRETO" not in json.dumps(g)


def test_consenso_e_p_mercato():
    cal = {"2027-01-11": {"macro": [{"giorno": "2027-01-13", "valuta": "USD", "evento": "Core CPI m/m",
                                     "previsione": "0.3%", "precedente": "0.2%", "quando": "2027-01-13T08:30:00-05:00"}]},
           "2027-01-14": {"macro": [{"giorno": "2027-01-13", "valuta": "USD", "evento": "Core CPI m/m",
                                     "previsione": "0.1%"}]}}
    p = _p(ff_titolo="Core CPI m/m")
    c = pe.consenso([p], cal)
    assert c["x"]["consenso"] == 0.3 and c["x"]["dal_calendario_del"] == "2027-01-11"
    m = pe.con_mercato([p], c, {"CPILFESL": {"sigma": 0.1}})
    assert 0.65 < m["x"]["p_mercato"] < 0.75  # P(X >= 0,25) con media 0,3 e sigma 0,1
    occ = _p(ff_titolo="Unemployment Rate", ff_livello=True, misura="variazione", confronto=">", soglia=0)
    cal2 = {"2027-01-04": {"macro": [{"giorno": "2027-01-13", "valuta": "USD", "evento": "Unemployment Rate",
                                      "previsione": "4.1%", "precedente": "4.0%"}]}}
    assert abs(pe.consenso([occ], cal2)["x"]["consenso"] - 0.1) < 1e-9
    assert pe.numero("45K") == 45 and pe.numero("-0.1%") == -0.1


def test_sigma_misurata_da_12_uscite():
    es = [{"serie": "S", "valore": 0.3, "consenso": 0.2}] * 12
    assert pe.sigma_misurata("S", es) == 0.1 and pe.sigma_misurata("S", es[:11]) is None


def test_prova_petrolio_conta_i_mesi_giusti():
    mesi = [f"20{10 + i // 12}-{i % 12 + 1:02d}-01" for i in range(40)]
    wti = {m: (90 if i % 4 else 80) * 1.0 for i, m in enumerate(mesi)}  # ogni 4 mesi −11%, poi +12%
    prezzi = {}
    v = 100.0
    for i, m in enumerate(mesi):
        v *= 1.001 if i % 4 == 0 else 1.004
        prezzi[m] = v
    storie = {"MCOILWTICO": wti, "CPIAUCSL": prezzi, "PPIFIS": prezzi, "RSAFS": prezzi, "PCEPILFE": prezzi}
    r = pe.prova_petrolio(storie, dal="2010-01-01", oggi="2013-04-01")["risultati"]["CPIAUCSL"]
    assert r["tutto_petrolio_giu"]["frequenza"] == 0.0 and r["tutto_tutti"]["frequenza"] > 0.6
