import json
from datetime import date, timedelta
from types import SimpleNamespace

from desk import attese_regole as ar


def _serie(valori):
    g0 = date(2024, 1, 1)
    return {(g0 + timedelta(days=i)).isoformat(): v for i, v in enumerate(valori)}


def test_scatta_e_riarmo():
    s = ar.stato_crisi(_serie([100.0] * 260 + [79.0]))
    assert s["scatta_oggi"] and not s["armato"]
    s = ar.stato_crisi(_serie([100.0] * 260 + [79.0, 78.0]))
    assert not s["scatta_oggi"] and s["ultimo_segnale"]
    s = ar.stato_crisi(_serie([100.0] * 300))
    assert s["armato"] and s["ultimo_segnale"] is None and s["calo"] == 0


def test_raccogli_scrive_e_mette_la_riga(tmp_path):
    (tmp_path / "mercato").mkdir()
    (tmp_path / "mercato" / "chiusure.json").write_text(json.dumps({"simboli": {"SPY": {"chiusure": _serie([100.0] * 260 + [79.0])}}}))
    e = ar.raccogli(SimpleNamespace(cartella_dati=tmp_path), date(2026, 12, 24))
    assert e["righe_brief"] and (tmp_path / "attese" / "ultimo.json").is_file()
