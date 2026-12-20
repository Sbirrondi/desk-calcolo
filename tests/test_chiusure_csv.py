"""B-124: le chiusure pubbliche scritte come <simbolo>.csv per `desk paper --csv` dal container."""

from desk import backtest as bt
from desk import mercato_pubblico as mp

DATI = {"generato": "2026-12-20T05:00:00+00:00", "simboli": {
    "AAA": {"chiusure": {"2026-12-17": 10.0, "2026-12-18": 11.5, "2026-12-16": None}, "valuta": "USD"},
    "EURUSD=X": {"chiusure": {"2026-12-18": 1.17}},
    "^VIX": {"chiusure": {"2026-12-18": 15.0}},
    "ROTTO": {"chiusure": {}, "errore": "nessun dato"}}}


def test_in_csv_legge_come_storico_csv(tmp_path):
    scritti = mp.in_csv(DATI, tmp_path)
    assert sorted(scritti) == ["AAA", "EURUSD=X", "^VIX"]
    s = bt.storico_csv(tmp_path / "AAA.csv")
    assert list(s.to_numpy()) == [10.0, 11.5] and str(s.index[-1].date()) == "2026-12-18"
    assert (tmp_path / "EURUSD=X.csv").exists() and not (tmp_path / "ROTTO.csv").exists()


def test_cli(tmp_path, monkeypatch, capsys):
    from desk.cli import main

    monkeypatch.setattr(mp, "_leggi_url", lambda url: DATI)
    assert main(["chiusure-csv", str(tmp_path / "c")]) == 0
    out = capsys.readouterr().out
    assert "3 simboli" in out and "2026-12-20T05:00" in out
    assert (tmp_path / "c" / "AAA.csv").exists()
