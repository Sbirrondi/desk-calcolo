"""Prove dei dati del banco con una release e un lettore Yahoo fittizi."""

import json
from datetime import date
from zipfile import ZipFile

import pandas as pd
import pytest

from desk import banco_dati as dati


OGGI = date(2026, 12, 16)  # mercoledì


@pytest.fixture
def archivio(tmp_path):
    file = tmp_path / "csv.zip"
    with ZipFile(file, "w") as z:
        z.writestr("catalogo.csv", """N.,id,Voce di Vincenzo / nome,Tipo,Fonte,Codice,Frequenza,Valuta,Rendimento
F23,SP500_TR,S&P 500,E,yahoo,^SP500TR,D,USD,TR
F14,SG_TREND,SG Trend,Z,pending,,D,USD,
""")
        z.writestr("vintage/SP500_TR.csv", """periodo,valore,noto_dal,qualita,fonte
2026-12-04,101,2026-12-04,mercato,yahoo
2026-12-07,102,2026-12-07,mercato,yahoo
2026-12-10,103.12345678901234,2026-12-10,mercato,yahoo
2026-12-14,104,2026-12-14,mercato,yahoo
""")
    return file


def test_archivio_locale_settimane_concluse_e_nessuna_ora_inventata(archivio, tmp_path, monkeypatch):
    monkeypatch.setattr(dati.backtest, "storico_yahoo", lambda *a: pytest.fail("rete"))
    dest = tmp_path / "input"
    manifest = dati.prepara(dest, tmp_path / "cache", OGGI, archivio=archivio, offline=True)
    assert len(manifest["mercati"]) == 32 + 6
    assert manifest["mercati"]["SG_TREND"]["giorno"]["errore"]
    assert manifest["mercati"]["SP500_TR"]["ora"]["errore"]
    assert not (tmp_path / "cache").exists()

    giorni, aperture, info = dati.leggi(dest, "giorno")
    assert info == manifest
    assert list(giorni) == ["SP500_TR"] and not aperture
    assert giorni["SP500_TR"].tolist() == [101, 102, 103.12345678901234, 104]
    settimane, _, _ = dati.leggi(dest, "settimana")
    assert settimane["SP500_TR"].index.equals(pd.to_datetime(["2026-12-04", "2026-12-11"]))
    assert settimane["SP500_TR"].tolist() == [101, 103.12345678901234]
    assert dati.leggi(dest, "ora")[:2] == ({}, {})


def _serie(barre):
    indice = ["2026-12-10", "2026-12-11", "2026-12-16"]
    if barre == "ora":
        indice = ["2026-12-11 09:30", "2026-12-11 10:30", "2026-12-16 09:30"]
    return pd.Series([50.0, 60.0, 999.0], index=pd.to_datetime(indice))


def test_una_sola_fonte_per_serie_e_riserva_indicata(archivio, tmp_path, monkeypatch):
    monkeypatch.setattr(dati, "_YAHOO", {"SP500_TR": "SPY", "SG_TREND": "DBMF"})
    monkeypatch.setattr(dati, "_EXTRA", ())
    monkeypatch.setattr(dati, "_SEGNALI", ())

    def yahoo(ticker, nome, barre):
        if ticker == "SPY" and barre == "giorno":
            pytest.fail("Scaricamento duplicato")
        if nome == "Open":
            return _serie(barre).iloc[1:]  # manca la prima apertura
        return _serie(barre)

    monkeypatch.setattr(dati.backtest, "storico_yahoo", yahoo)
    manifest = dati.prepara(tmp_path, tmp_path / "cache", OGGI, archivio=archivio)
    giorno, _, _ = dati.leggi(tmp_path, "giorno")
    ora, aperture, _ = dati.leggi(tmp_path, "ora")
    assert giorno["SP500_TR"].iloc[-1] == 104
    assert giorno["SG_TREND"].tolist() == [50, 60]
    assert ora["SP500_TR"].tolist() == [50, 60]
    assert not aperture
    mercati = manifest["mercati"]
    assert mercati["SP500_TR"]["giorno"]["origine"] == "market-data-archive"
    assert mercati["SP500_TR"]["ora"]["codice"] == "SPY"
    assert mercati["SP500_TR"]["ora"]["proxy"]
    assert mercati["SG_TREND"]["settimana"]["motivo_sostituzione"]


def test_release_irraggiungibile_cache_e_segnali_separati(tmp_path, monkeypatch):
    def assente(*args, **kwargs):
        raise ValueError("errore riservato")

    chiamate = []

    def yahoo(ticker, nome, barre):
        chiamate.append((ticker, nome, barre))
        if ticker == "^VIX3M":
            raise OSError("errore riservato")
        return _serie(barre) - int(nome == "Open")

    monkeypatch.setattr(dati.banco_archivio, "carica", assente)
    monkeypatch.setattr(dati.backtest, "storico_yahoo", yahoo)
    cache = tmp_path / "cache"
    manifest = dati.prepara(tmp_path, cache, OGGI)
    assert "riservato" not in json.dumps(manifest)
    assert manifest["avviso"]
    assert len(chiamate) == len(set(chiamate))
    assert all(b == "ora" for _, nome, b in chiamate if nome == "Open")
    assert set(manifest["segnali"]) == {"^VIX", "^VIX3M", "^GSPC"}
    assert manifest["segnali"]["^VIX3M"]["giorno"]["errore"]
    assert "^VIX" not in manifest["mercati"]
    assert not manifest["mercati"]["EURUSD=X"]["ora"]["proxy"]
    chiusure, aperture, _ = dati.leggi(tmp_path, "ora")
    assert chiusure["^VIX"].tolist() == [50, 60]
    assert aperture["SP500_TR"].tolist() == [49, 59]
    assert "EURUSD=X" not in aperture and "^VIX" not in aperture
    assert "^VIX3M" not in chiusure

    chiamate.clear()
    replica = tmp_path / "replica"
    assert dati.prepara(replica, cache, OGGI) == manifest
    assert chiamate == [("^VIX3M", "Close", b) for b in ("giorno", "ora")]
    for file in tmp_path.glob("*.csv.gz"):
        assert file.read_bytes()[4:8] == bytes(4)  # mtime gzip indipendente dall'ora della run
        assert file.read_bytes() == (replica / file.name).read_bytes()


def test_nessuna_ricerca_in_rete_per_file_assente(tmp_path, monkeypatch):
    monkeypatch.setattr(dati.backtest, "storico_yahoo", lambda *a: pytest.fail("rete"))
    with pytest.raises(ValueError):
        dati.prepara(tmp_path, tmp_path, OGGI, offline=True)
    with pytest.raises(ValueError):
        dati.prepara(tmp_path, tmp_path, OGGI, archivio=tmp_path / "assente.zip")
    with pytest.raises(ValueError):
        dati.leggi(tmp_path, "mese")
