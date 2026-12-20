import hashlib
import json
from datetime import date
from io import BytesIO
from unittest.mock import Mock
from urllib.request import HTTPRedirectHandler
from zipfile import ZipFile

import pytest

from desk import fonti_esterne as fonti

OGGI = date(2026, 12, 12)


@pytest.fixture(autouse=True)
def http(monkeypatch):
    monkeypatch.delenv("MDA_TOKEN", raising=False)
    trasporto = Mock(side_effect=AssertionError("Richiesta inattesa"))
    monkeypatch.setattr(fonti, "urlopen", trasporto)
    return trasporto


def _cockpit(giorno="2026-12-10", **strategia):
    oggi = {"stato": "Espansione", "esposizione_%": 80, "vol_attesa_%": 15}
    payload = {
        "snapshot": {"data": giorno, "tattico": {"stato": "Espansione", "punteggio": 0.6}},
        "strategia": {"oggi": oggi | strategia},
    }
    return BytesIO(json.dumps(payload).encode())


def test_cockpit_al_limite_di_eta_senza_token(http):
    http.side_effect = [_cockpit()]
    regime = fonti.leggi(OGGI, {"eta_massima_giorni": 2})
    assert regime["disponibile"] and regime["nome"] == "Espansione"
    assert regime["data"] == "2026-12-10" and regime["eta_giorni"] == 2
    assert regime["punteggio"] == 0.6 and regime["vol_attesa_pct"] == 15
    assert regime["esposizione_pct"] == 80 and not regime["macro"]["disponibile"]
    http.assert_called_once()
    richiesta = http.call_args.args[0]
    assert richiesta.full_url == regime["fonte"] == fonti.COCKPIT
    assert not richiesta.has_header("Authorization")


@pytest.mark.parametrize(("giorno", "eta"), [("2026-12-09", 3), ("2026-12-13", -1)])
def test_cockpit_fuori_finestra_dichiara_eta_e_non_propaga_il_segnale(http, giorno, eta):
    http.side_effect = [_cockpit(giorno)]
    regime = fonti.regime(OGGI, eta_massima=2)
    assert not regime["disponibile"] and regime["motivo"]
    assert regime["data"] == giorno and regime["eta_giorni"] == eta
    assert regime.get("esposizione_pct") is None


@pytest.mark.parametrize("risposta", [
    TimeoutError(), BytesIO(b"<html>errore</html>"), BytesIO(b'{"snapshot":null}'),
    _cockpit(stato="Crisi"), _cockpit(**{"vol_attesa_%": -1}),
    _cockpit(**{"esposizione_%": True}), _cockpit(**{"vol_attesa_%": float("nan")}),
])
def test_cockpit_assente_o_incoerente(http, risposta):
    http.side_effect = [risposta]
    regime = fonti.regime(OGGI, eta_massima=4)
    assert not regime["disponibile"] and regime["motivo"]


def _archivio():
    dati = BytesIO()
    with ZipFile(dati, "w") as z:
        z.writestr("catalogo.csv", "N.,id,Unità\nM1,PIL,%\nM2,CPI,%\nM3,PMI,indice\nA1,SPY,USD\n")
        z.writestr("serie/PIL.csv", "periodo,valore\n2026-09-30,99\n")
        z.writestr("vintage/PIL.csv", (
            "periodo,noto_dal,valore,qualita,fonte\n"
            "2026-09-30,2026-12-13,99,revisione,Esempio\n"
            "2026-09-30,2026-12-10,2.1,revisione,Esempio\n"
            "2026-09-30,2026-10-30,1.9,stima,Esempio\n"
            "2026-06-30,2026-12-12,9,revisione,Esempio\n"
        ))
        z.writestr("vintage/CPI.csv", (
            "periodo,noto_dal,valore,qualita,fonte\n2026-11-30,2026-12-15,3,stima,Esempio\n"
        ))
        # Per PMI manca il file. SPY non è una serie macro.
    return dati.getvalue()


def _release(dati):
    digest = "sha256:" + hashlib.sha256(dati).hexdigest()
    assets = [{"name": "altro.zip", "id": 41}, {"name": "csv.zip", "id": 42, "digest": digest}]
    return BytesIO(json.dumps({"assets": assets}).encode())


def test_macro_seleziona_ultimo_periodo_e_revisione_gia_pubblicata(http, monkeypatch):
    monkeypatch.setenv("MDA_TOKEN", "solo-test")
    dati = _archivio()
    http.side_effect = [_cockpit(), _release(dati), BytesIO(dati)]
    macro = fonti.leggi(OGGI, {})["macro"]
    assert macro["disponibile"] and set(macro["mancanti"]) == {"CPI", "PMI"}
    assert macro["serie"] == {"PIL": {
        "periodo": "2026-09-30", "noto_dal": "2026-12-10", "eta_giorni": 2, "valore": 2.1,
        "qualita": "revisione", "fonte": "Esempio", "unita": "%",
    }}
    cockpit, release, asset = (chiamata.args[0] for chiamata in http.call_args_list)
    assert not cockpit.has_header("Authorization")
    assert release.full_url.endswith("/releases/tags/archivio")
    assert asset.full_url.endswith("/releases/assets/42")
    for richiesta in (release, asset):
        assert richiesta.get_header("Authorization") == "Bearer solo-test"
    assert asset.get_header("Accept") == "application/octet-stream"
    reindirizzata = HTTPRedirectHandler().redirect_request(
        asset, None, 302, "", {}, "https://esempio.invalid/csv.zip")
    assert not reindirizzata.has_header("Authorization")


@pytest.mark.parametrize("errore", ["digest", "zip", "rete", "asset"])
def test_errore_archivio_non_espone_il_token_ne_invalida_il_cockpit(http, monkeypatch, caplog, errore):
    monkeypatch.setenv("MDA_TOKEN", "solo-test")
    dati = _archivio()
    guasto = {
        "digest": [_release(b"diverso"), BytesIO(dati)],
        "zip": [_release(b"illeggibile"), BytesIO(b"illeggibile")],
        "rete": [OSError("errore con token solo-test")],
        "asset": [BytesIO(b'{"assets":[]}')],
    }
    http.side_effect = [_cockpit(), *guasto[errore]]
    regime = fonti.leggi(OGGI, {})
    assert regime["disponibile"] and not regime["macro"]["disponibile"]
    assert "solo-test" not in json.dumps(regime) + caplog.text
