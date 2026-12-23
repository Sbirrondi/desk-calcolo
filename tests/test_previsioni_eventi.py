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
