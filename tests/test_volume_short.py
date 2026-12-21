"""B-142. Archivio del volume short giornaliero FINRA e sorgente finra:, dati finti senza rete."""

from datetime import date

import pandas as pd
import pytest

from desk import volume_short as vs

CNMS = ("Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market\n"
        "20260105|SPY|600|10|1000|B,Q,N\n20260105|QQQ|300|0|1000|B,Q,N\n20260105|AAPL|1|0|2|Q\n")
VECCHIO = "Date|Symbol|ShortVolume|TotalVolume|Market\n20090803|SPY|40|100|Q\n"


def test_legge_solo_i_simboli_scelti_e_riconosce_le_colonne():
    assert vs.leggi(CNMS, {"SPY", "QQQ"}) == {"SPY": (600, 1000), "QQQ": (300, 1000)}
    assert vs.leggi(VECCHIO, {"SPY"}) == {"SPY": (40, 100)}
    assert vs.leggi(VECCHIO.replace("|SPY|", "|QQQQ|"), {"QQQ"}) == {"QQQ": (40, 100)}  # nome fino al 2011


def _http(file: dict):
    def http(url: str) -> bytes:
        for k, v in file.items():
            if k in url:
                return v.encode()
        raise OSError("404")
    return http


def test_un_giorno_dal_consolidato_o_dalla_somma_delle_sedi():
    assert vs.giorno(_http({"CNMSshvol20260105": CNMS}), date(2026, 1, 5), {"SPY"}) == (
        "CNMS", {"SPY": (600, 1000)})
    sedi = {"FNSQshvol20090803": VECCHIO, "FNYXshvol20090803": VECCHIO}
    assert vs.giorno(_http(sedi), date(2009, 8, 3), {"SPY"}) == ("FNSQ+FNYX", {"SPY": (80, 200)})
    assert vs.giorno(_http({}), date(2026, 1, 1), {"SPY"}) is None  # festivo: nessun file


def test_archivio_incrementale_per_anno(tmp_path):
    http = _http({"CNMSshvol20260105": CNMS, "CNMSshvol20260106": CNMS.replace("20260105", "20260106")})
    n = vs.aggiorna(http, date(2026, 1, 5), date(2026, 1, 7), tmp_path, simboli={"SPY"})
    assert n == 2
    testo = (tmp_path / vs.CARTELLA / "2026.csv").read_text()
    assert testo.splitlines()[0] == "data,simbolo,short,totale,fonte"
    assert "2026-01-06,SPY,600,1000,CNMS" in testo
    chiamate = []
    assert vs.aggiorna(lambda u: chiamate.append(u) or b"", date(2026, 1, 5), date(2026, 1, 6), tmp_path,
                       simboli={"SPY"}) == 0
    assert chiamate == []  # i giorni già in archivio non si riscaricano


def test_la_quota_vale_dalla_seduta_dopo():
    testo = "data,simbolo,short,totale,fonte\n2026-01-05,SPY,600,1000,CNMS\n2026-01-06,SPY,500,1000,CNMS\n"
    s = vs.serie([testo], "SPY")
    assert pd.Timestamp("2026-01-05") not in s.index  # il file esce la sera: si usa dal giorno dopo
    assert s[pd.Timestamp("2026-01-06")] == pytest.approx(0.6)
    assert s[pd.Timestamp("2026-01-07")] == pytest.approx(0.5)


def test_un_simbolo_nuovo_riscarica_i_giorni_senza_doppioni(tmp_path):
    http = _http({"CNMSshvol20260105": CNMS})
    vs.aggiorna(http, date(2026, 1, 5), date(2026, 1, 6), tmp_path, simboli={"SPY"})
    assert vs.aggiorna(http, date(2026, 1, 5), date(2026, 1, 6), tmp_path, simboli={"SPY", "QQQ"}) == 1
    righe = (tmp_path / vs.CARTELLA / "2026.csv").read_text().splitlines()
    assert righe[1:] == ["2026-01-05,QQQ,300,1000,CNMS", "2026-01-05,SPY,600,1000,CNMS"]
