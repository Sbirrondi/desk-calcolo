import json
from datetime import date

import pandas as pd
import pytest

from desk import banco_dati as dati
from desk import banco_segnali as bs
from desk import fonti_quant as fq

OGGI = date(2026, 12, 14)  # lunedì
VENERDI = pd.Timestamp("2026-12-11")


@pytest.fixture
def fonti(monkeypatch):
    chiamate = []

    def carica(chiave):
        chiamate.append(chiave)
        return pd.Series([0.12345678901234567, 2.0, 3.0], index=pd.bdate_range(VENERDI, periods=3))

    monkeypatch.setattr(fq, "storico_segnale", carica)
    monkeypatch.setattr(fq, "AVVISI", [])
    monkeypatch.setenv("SEC_USER_AGENT", "solo-test")
    return chiamate


def test_solo_archivi_locali_offline(tmp_path, fonti):
    info = bs.prepara(tmp_path, tmp_path, OGGI, offline=True)
    segnali = bs.leggi(tmp_path)
    locali = {"riunioni:FOMC", *(f"insider:{t}" for t in bs.AZIONI)}
    assert set(fonti) == set(segnali) == locali
    assert "errore" in info["sue:AAPL"] and "errore" in info["fred:IR3TIB01GBM156N"]
    assert info["insider:KEY"]["ultima"] == OGGI.isoformat()


def test_ritardo_sue_e_cache_giornaliera(tmp_path, fonti):
    assert set(bs.TASSI) == set(dati.CAMBI)
    info = bs.prepara(tmp_path, tmp_path, OGGI)
    segnali = bs.leggi(tmp_path)
    assert len(segnali) == len(set(fonti)) == len(fonti) == 13  # include DTB3 per tutte le frequenze
    assert "fred:DTB3" in segnali
    assert list(segnali["sue:AAPL"].index) == [pd.Timestamp(OGGI)]
    assert segnali["sue:AAPL"].iloc[0] == 0.12345678901234567
    for chiave in ("fred:IR3TIB01USM156N", "insider:FITB"):
        assert segnali[chiave].index[0] == VENERDI  # ritardo già nella fonte
    fonti.clear()
    assert info == bs.prepara(tmp_path / "replica", tmp_path, OGGI)
    assert len(fonti) == 5 and not any(k.startswith(("fred:", "sue:")) for k in fonti)
    for k, s in bs.leggi(tmp_path / "replica").items():
        pd.testing.assert_series_equal(s, segnali[k])
    bs.prepara(tmp_path, tmp_path, date(2026, 12, 15))
    assert "sue:AAPL" in fonti


def test_senza_contatto_non_chiama_sec(tmp_path, fonti, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", " ")
    info = bs.prepara(tmp_path, tmp_path, OGGI)
    assert not any(k.startswith("sue:") for k in fonti)
    assert "errore" in info["sue:MSFT"]
    assert "fred:IR3TIB01EZM156N" in bs.leggi(tmp_path)


def test_fonti_mancanti_niente_zeri_ne_contatti(tmp_path, fonti, monkeypatch):
    originale = fq.storico_segnale

    def parziale(chiave):
        if chiave == "sue:AAPL":
            fq.AVVISI.append("AAPL indisponibile")
            return originale(chiave) * 0.0
        if chiave.startswith("fred:"):
            raise OSError("dettagli sensibili")
        return originale(chiave)

    monkeypatch.setattr(fq, "storico_segnale", parziale)
    monkeypatch.setattr(fq, "_scarica", lambda url: b"<html>FRED indisponibile</html>")
    info = bs.prepara(tmp_path, tmp_path, OGGI)
    assert "dettagli sensibili" not in json.dumps(info, allow_nan=False)
    assert "errore" in info["sue:AAPL"] and "errore" in info["fred:IR3TIB01USM156N"]
    segnali = bs.leggi(tmp_path)
    assert "sue:AAPL" not in segnali and "sue:MSFT" in segnali
    monkeypatch.setattr(fq, "storico_segnale", originale)
    bs.prepara(tmp_path, tmp_path, OGGI)
    assert "sue:AAPL" in bs.leggi(tmp_path)  # riprova il deposito mancato


def test_nessuna_fonte(tmp_path, monkeypatch):
    def assente(chiave):
        raise FileNotFoundError

    monkeypatch.setattr(fq, "storico_segnale", assente)
    info = bs.prepara(tmp_path, tmp_path, OGGI, offline=True)
    assert all("errore" in s for s in info.values()) and not bs.leggi(tmp_path)


def test_dtb3_fonte_tabellare_ufficiale_se_csv_bloccato(monkeypatch):
    def negato(_):
        raise OSError("403")

    monkeypatch.setattr(fq, "storico_segnale", negato)
    pagina = b"<title>Table Data - DTB3</title>\n #2026-03-16| 4.10\n #2026-03-17|  .\n #2026-03-18| 4.17\n"
    monkeypatch.setattr(fq, "_scarica", lambda url: pagina)
    s = bs._carica("fred:DTB3")
    assert s.index.min() == pd.Timestamp("2026-03-18")
    assert s.iloc[0] == 4.10
    assert s.loc["2026-03-20"] == 4.17
    with pytest.raises(OSError):
        bs._carica("fred:ALTRO")
