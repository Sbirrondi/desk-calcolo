"""Chiusure del mattino dal repo pubblico: file, fonte e scelta della fonte (senza rete)."""

import json
from datetime import date, datetime, timezone

from desk.dati import fonte_predefinita
from desk.mercato_pubblico import FontePubblica, componi, leggi_simboli, quotazione, scarica, scrivi


def _chiusure(n=30, inizio=100.0):
    return {f"2026-11-{g:02d}" if g <= 30 else f"2026-12-{g - 30:02d}": inizio + g for g in range(1, n + 1)}


def test_quotazione_come_yahoo():
    q = quotazione("SPY", _chiusure(30), "USD")
    assert q.prezzo == 130.0 and q.data == "2026-11-30" and q.valuta == "USD"
    assert q.var_1g_pct == round((130 / 129 - 1) * 100, 2)
    assert q.var_5g_pct == round((130 / 125 - 1) * 100, 2)
    assert q.var_1m_pct == round((130 / 109 - 1) * 100, 2)
    assert quotazione("X", {}).errore == "nessun dato"


def test_scarica_non_si_ferma_su_un_errore(tmp_path):
    def storia(t, dal):
        if t == "ROTTO":
            raise RuntimeError("404")
        if t == "VUOTO":
            return {"chiusure": {}}
        return {"chiusure": {"2026-12-18": 10.0}, "valuta": "EUR"}

    dati = scarica(["A", "ROTTO", "VUOTO", "A"], oggi=date(2026, 12, 20), storia=storia)
    assert dati["simboli_ok"] == 1 and dati["simboli_totali"] == 3
    assert "RuntimeError" in dati["simboli"]["ROTTO"]["errore"]
    assert dati["simboli"]["VUOTO"]["errore"] == "nessun dato"
    f = scrivi(dati, tmp_path / "dati" / "mercato" / "chiusure.json")
    assert json.loads(f.read_text())["simboli"]["A"]["valuta"] == "EUR"


def test_fonte_pubblica_legge_una_volta():
    chiamate = []
    dati = componi({"SPY": {"chiusure": _chiusure(10), "valuta": "USD"},
                    "ROTTO": {"chiusure": {}, "errore": "HTTPError: 404"}},
                   ora=datetime(2026, 12, 21, 4, 20, tzinfo=timezone.utc))

    def leggi(url):
        chiamate.append(url)
        return dati

    f = FontePubblica(url="https://esempio/chiusure.json", leggi=leggi)
    q = f.quotazioni(["SPY", "ROTTO", "MANCA"])
    assert q["SPY"].prezzo == 110.0 and q["SPY"].errore is None
    assert q["ROTTO"].errore == "HTTPError: 404"
    assert "non presente" in q["MANCA"].errore
    assert list(f.chiusure("SPY", date(2026, 11, 9))) == [date(2026, 11, 9), date(2026, 11, 10)]
    assert f.scheda("SPY").quotazione.prezzo == 110.0
    assert chiamate == ["https://esempio/chiusure.json"]


def test_leggi_simboli_salta_commenti(tmp_path):
    p = tmp_path / "s.txt"
    p.write_text("# commento\nSPY\n\n EURUSD=X \n")
    assert leggi_simboli(p) == ["SPY", "EURUSD=X"]


def test_variabile_sceglie_la_fonte_pubblica(monkeypatch):
    monkeypatch.setenv("DESK_FONTE", "pubblica")
    assert isinstance(fonte_predefinita(), FontePubblica)
    monkeypatch.delenv("DESK_FONTE")
    assert not isinstance(fonte_predefinita(), FontePubblica)
