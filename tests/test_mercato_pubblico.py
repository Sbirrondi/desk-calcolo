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


def test_chiusura_in_ritardo_rispetto_all_ultima_seduta_della_sua_borsa():
    """23/12/2026: il giro delle 04:23 UTC aveva SPY fermo al 21/12 e risultava riuscito."""
    from datetime import date

    from desk import mercato_pubblico as mp

    oggi = date(2026, 12, 23)
    assert mp.in_ritardo("SPY", {"2026-12-21": 731.0}, oggi)
    assert not mp.in_ritardo("SPY", {"2026-12-22": 731.0}, oggi)
    assert not mp.in_ritardo("SPY", {"2026-12-24": 1.0}, date(2026, 12, 28))  # 25/12 chiusa, 24/12 è l'ultima
    assert mp.in_ritardo("BTC-USD", {"2026-12-21": 1.0}, oggi) and not mp.in_ritardo("X", {}, oggi)


def test_giro_con_dati_vecchi_non_e_riuscito():
    from datetime import date

    from desk import mercato_pubblico as mp

    oggi = date(2026, 12, 23)
    fresco = {"chiusure": {"2026-12-22": 1.0}}
    vecchio = {"chiusure": {"2026-12-21": 1.0}}
    tutti_freschi = {"simboli": {"SPY": fresco, "QQQ": fresco, "COPN.SW": {"chiusure": {}}}}
    assert mp.vecchi(tutti_freschi, oggi) == {"vecchi": [], "bloccante": False}
    spy_fermo = {"simboli": {"SPY": vecchio, **{f"T{i}": fresco for i in range(9)}}}
    assert mp.vecchi(spy_fermo, oggi) == {"vecchi": ["SPY"], "bloccante": True}
    pochi = {"simboli": {"SPY": fresco, "T1": vecchio, **{f"T{i}": fresco for i in range(2, 10)}}}
    assert mp.vecchi(pochi, oggi)["bloccante"] is False  # 1 su 10: un titolo sospeso non ferma il giro
    tanti = {"simboli": {"SPY": fresco, **{f"T{i}": vecchio for i in range(3)}, **{f"F{i}": fresco for i in range(6)}}}
    assert mp.vecchi(tanti, oggi)["bloccante"] is True  # 3 su 10 oltre la soglia del 20%


def test_barra_di_oggi_non_nasconde_la_seduta_di_ieri_mancante():
    from desk import mercato_pubblico as mp

    assert mp.in_ritardo("SPY", {"2026-12-21": 731.0, "2026-12-23": 732.0}, date(2026, 12, 23))
    assert not mp.in_ritardo("SPY", {"2026-12-22": 731.0, "2026-12-23": 732.0}, date(2026, 12, 23))


def test_conserva_le_sedute_perse_ma_non_dopo_un_frazionamento():
    from desk import mercato_pubblico as mp

    prima = {"generato": "2026-12-23T12:00:00+00:00", "simboli": {t: {"chiusure": {"2026-12-21": 100.0, "2026-12-22": 101.0, "2026-12-23": 99.0}} for t in "ABC"}}
    barre_prima = {"simboli": {"A": {"2026-12-22": [102, 100, 101.0]}}}
    dati = {"simboli": {"A": {"chiusure": {"2026-12-21": 100.0, "2026-12-23": 98.0}}, "B": {"chiusure": {"2026-12-21": 50.0, "2026-12-23": 49.0}},
                        "C": {"chiusure": {"2026-12-21": 100.0, "2026-12-22": 100.7}, "stimate": ["2026-12-22"]}}}
    barre = {"simboli": {}}
    assert mp.conserva(dati, barre, prima, barre_prima) == ["A 2026-12-22", "C 2026-12-22"]
    assert dati["simboli"]["A"]["chiusure"] == {"2026-12-21": 100.0, "2026-12-22": 101.0, "2026-12-23": 98.0}  # oggi non era finita
    assert "2026-12-22" not in dati["simboli"]["B"]["chiusure"] and dati["simboli"]["C"] == {
        "chiusure": {"2026-12-21": 100.0, "2026-12-22": 101.0}, "stimate": []}
    assert barre["simboli"]["A"]["2026-12-22"] == [102, 100, 101.0]
    assert mp.conserva(dati, barre, {}, {}) == []
    prima["simboli"]["A"]["stimate"] = ["2026-12-22"]  # la vecchia era una stima: meglio di niente, ma si dice
    nuovo = {"simboli": {"A": {"chiusure": {"2026-12-21": 100.0}}}}
    assert mp.conserva(nuovo, {}, prima, {}) == ["A 2026-12-22"] and nuovo["simboli"]["A"]["stimate"] == ["2026-12-22"]
