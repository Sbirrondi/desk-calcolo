"""Il banco legge il formato di market-data-archive senza accedere alla rete."""

import hashlib
import io
import json
from datetime import date
from zipfile import ZipFile

import pandas as pd
import pytest

from desk import banco_archivio, fonti_esterne


OGGI = date(2026, 12, 16)


def _zip(ultimo="110"):
    dati = io.BytesIO()
    with ZipFile(dati, "w") as z:
        z.writestr("catalogo.csv", """N.,id,Voce di Vincenzo / nome,Tipo,Fonte,Codice,Frequenza,Valuta,Rendimento
F01,BOND,Titoli di Stato,R,synth,bills,D,USD,TR
F05,TIPS,Indicizzati,R,synth,tips_ladder,D,USD,TR
F12,GOLD,Oro,P,yahoo,GC=F,D,USD,
F14,TREND,Trend,Z,pending,,D,USD,
F23,SP500,Azioni,E,yahoo,^SP500TR,D,USD,TR
M01,CPI,Inflazione,E,fred,CPI,M,USD,
,CTRL,Controllo,E,yahoo,XYZ,D,USD,
""")
        testa = "periodo,valore,noto_dal,qualita,fonte\n"
        z.writestr("serie/BOND.csv", "periodo,valore\n2026-12-11,999\n")
        z.writestr("vintage/BOND.csv", testa + f"""2026-12-11,999,2026-12-15,osservato,synth
2026-12-16,{ultimo},2026-12-16,mercato,synth
2026-12-11,100,2026-12-11,mercato,synth
2026-12-14,101,2026-12-15,osservato,synth
2026-12-15,102,2026-12-15,stimato,synth
2026-12-17,500,2026-12-17,mercato,synth
""")
        z.writestr("vintage/TIPS.csv", testa + "2026-12-11,90,2026-12-12,osservato,synth\n")
        z.writestr("vintage/GOLD.csv", testa + "2026-12-11,NaN,2026-12-11,mercato,yahoo\n")
        z.writestr("vintage/SP500.csv", testa + """2026-12-11,104,2026-12-11,mercato,yahoo
2026-12-11,109,2026-12-11,mercato,yahoo
""")
    return dati.getvalue()


def _sha(dati):
    return hashlib.sha256(dati).hexdigest()


def test_vintage_senza_revisioni_ritardi_stime_o_riempimenti(tmp_path, monkeypatch):
    monkeypatch.setattr(fonti_esterne, "_scarica", lambda *a, **k: pytest.fail("rete"))
    locale = tmp_path / "locale.zip"
    locale.write_bytes(_zip())
    cache = tmp_path / "cache"

    serie, info = banco_archivio.carica(cache, OGGI, locale=locale)
    assert not cache.exists()
    assert set(serie) == {"BOND"}
    assert serie["BOND"].index.equals(pd.to_datetime(["2026-12-11", "2026-12-16"]))
    assert serie["BOND"].tolist() == [100, 110]
    assert info["sha256"] == _sha(locale.read_bytes())
    mercati = info["mercati"]
    assert set(mercati) == {"BOND", "TIPS", "GOLD", "TREND", "SP500"}
    assert mercati["BOND"]["ricostruita"]
    assert mercati["BOND"]["barre"] == 2
    assert mercati["BOND"]["ultima"] == OGGI.isoformat()
    assert mercati["GOLD"]["tipo"] == "P"
    assert mercati["GOLD"]["proxy"]
    for codice in ("TIPS", "GOLD", "TREND", "SP500"):
        assert mercati[codice]["errore"]
    assert str(tmp_path) not in json.dumps(info, allow_nan=False)


def test_release_cache_rivalidata_e_sostituita_solo_con_checksum_verificato(tmp_path, monkeypatch):
    monkeypatch.setenv("MDA_TOKEN", "fittizio")
    chiamate = []
    dati = _zip()
    digest = _sha(dati)

    def scarica(url, limite, token="", *, binario=False):
        assert token == "fittizio"
        chiamate.append(binario)
        if binario:
            assert url == f"{fonti_esterne._ARCHIVIO}/assets/17"
            return dati
        assert url == f"{fonti_esterne._ARCHIVIO}/tags/archivio"
        asset = {"name": "csv.zip", "id": 17, "digest": "sha256:" + digest}
        return json.dumps({"assets": [{"name": "altro"}, asset]}).encode()

    monkeypatch.setattr(fonti_esterne, "_scarica", scarica)
    for _ in range(2):
        _, info = banco_archivio.carica(tmp_path, OGGI)
        assert info["sha256"] == digest
        assert "fittizio" not in json.dumps(info)
    assert chiamate == [False, True, False]
    cache = tmp_path / "csv.zip"
    assert cache.read_bytes() == dati
    cache.write_bytes(b"cache corrotta")
    banco_archivio.carica(tmp_path, OGGI)
    assert cache.read_bytes() == dati

    digest = _sha(_zip("120"))
    with pytest.raises(ValueError):
        banco_archivio.carica(tmp_path, OGGI)
    assert cache.read_bytes() == dati
    dati = _zip("120")
    serie, _ = banco_archivio.carica(tmp_path, OGGI)
    assert serie["BOND"].iloc[-1] == 120
    assert cache.read_bytes() == dati


@pytest.mark.parametrize("token", ["", "fittizio"])
def test_release_inaccessibile_errore_sicuro_senza_riuso_di_cache_vecchia(tmp_path, monkeypatch, token):
    def scarica(url, limite, token="", **kwargs):
        raise OSError("dettagli riservati " + token)

    monkeypatch.setattr(fonti_esterne, "_scarica", scarica)
    monkeypatch.setenv("MDA_TOKEN", token)
    (tmp_path / "csv.zip").write_bytes(_zip())
    with pytest.raises(ValueError) as errore:
        banco_archivio.carica(tmp_path, OGGI)
    assert "riservati" not in str(errore.value)
    assert "fittizio" not in str(errore.value)


def test_file_illeggibile_non_attiva_lo_scaricamento(tmp_path, monkeypatch):
    monkeypatch.setattr(fonti_esterne, "_scarica", lambda *a, **k: pytest.fail("rete"))
    locale = tmp_path / "locale.zip"
    locale.write_bytes(b"invalido")
    with pytest.raises(ValueError):
        banco_archivio.carica(tmp_path, OGGI, locale=locale)


@pytest.mark.parametrize("ultimo", ["0", "-4", "inf"])
def test_prezzi_non_validi_escludono_il_mercato(tmp_path, ultimo):
    locale = tmp_path / "locale.zip"
    locale.write_bytes(_zip(ultimo))
    serie, info = banco_archivio.carica(tmp_path, OGGI, locale=locale)
    assert "BOND" not in serie
    assert info["mercati"]["BOND"]["errore"]


def test_rifiuta_gia_la_release_senza_digest(tmp_path, monkeypatch):
    def scarica(url, limite, token="", *, binario=False):
        assert not binario
        return b'{"assets":[{"name":"csv.zip","id":17,"digest":null}]}'

    monkeypatch.setattr(fonti_esterne, "_scarica", scarica)
    with pytest.raises(ValueError):
        banco_archivio.carica(tmp_path, OGGI)
    assert not (tmp_path / "csv.zip").exists()
