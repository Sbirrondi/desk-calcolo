"""B-074. Future, scorte EIA e COT finti, nessuna rete."""

import re
from datetime import date, timedelta

import pytest

from desk import cli, materie_prime as mp
from desk.config import Config

OGGI = date(2026, 12, 21)


def _serie(prima, dopo, n=70, fine=date(2026, 12, 18)):
    giorni = [fine - timedelta(days=i) for i in range(n)][::-1]
    return {g: (dopo if g == fine else prima) for g in giorni}


def test_contratto_differito_salta_i_mesi_non_quotati():
    assert mp.contratto_differito("CL", "NYM", "FGHJKMNQUVXZ", OGGI) == ("CLM27.NYM", date(2027, 6, 1))
    assert mp.contratto_differito("GC", "CMX", "GJMQVZ", OGGI) == ("GCM27.CMX", date(2027, 6, 1))
    assert mp.contratto_differito("HG", "CMX", "HKNUZ", date(2026, 3, 5))[0] == "HGU26.CMX"
    assert mp.contratto_differito("CL", "NYM", "FGHJKMNQUVXZ", date(2026, 8, 1))[0] == "CLG27.NYM"


def test_curva_backwardation_e_contango_solo_sulla_stessa_seduta():
    prezzi = {"CL=F": _serie(60, 66), "CLM27.NYM": _serie(60, 62.7), "GC=F": _serie(4000, 4000),
              "GCM27.CMX": _serie(4100, 4100, fine=date(2026, 12, 17)), "URA": _serie(40, 44)}
    c = mp.curve(prezzi, OGGI)
    assert c["Petrolio WTI"]["prezzo"] == 66 and c["Petrolio WTI"]["variazioni"][20] == pytest.approx(.1)
    assert c["Petrolio WTI"]["pendenza"] == pytest.approx(-.05)
    assert c["Petrolio WTI"]["annua"] == pytest.approx(-.05 * 12 / 5)
    assert c["Oro"]["pendenza"] is None  # differito fermo a un'altra seduta
    assert c["Uranio (ETF URA)"]["variazioni"][60] == pytest.approx(.1)
    assert c["Rame"]["prezzo"] is None


CSV_EIA = "\n".join(["Date,Value"] + [f"{a}-12-11,{v}" for a, v in
                                      ((2021, 400), (2022, 410), (2023, 420), (2024, 430), (2025, 440))]
                    + ["2026-12-04,430", "2026-12-11,425", "2026-12-25,1"])


def test_scorte_contro_la_media_dei_cinque_anni():
    serie = mp.leggi_eia(CSV_EIA.encode())
    assert serie[date(2026, 12, 11)] == 425
    s = mp.scorte(serie, OGGI)
    assert s["al"] == date(2026, 12, 11) and s["settimana"] == -5
    assert s["media_5_anni"] == pytest.approx(420) and s["scarto"] == pytest.approx(425 / 420 - 1)
    assert mp.scorte({}, OGGI) is None


def test_cli_senza_rete(tmp_path, monkeypatch, capsys):
    prezzi = {s: _serie(100, 101) for s in mp.simboli(OGGI)}
    eia = {nome: CSV_EIA.encode() for nome in mp.EIA}
    monkeypatch.setattr(cli, "carica_config", lambda: Config(tmp_path))
    monkeypatch.setattr(mp, "scarica_prezzi", lambda oggi: prezzi)
    monkeypatch.setattr(mp, "scarica_eia", lambda: eia)
    monkeypatch.setattr(mp, "date", type("Oggi", (date,), {"today": lambda: OGGI}))
    percorso = tmp_path / "dati" / "materie_prime" / "ultimo.md"
    assert cli.main(["materie-prime", "--prova"]) == 0 and not percorso.exists()
    capsys.readouterr()
    assert cli.main(["materie-prime"]) == 0
    testo = percorso.read_text()
    assert capsys.readouterr().out == testo
    assert "CLM27.NYM" in testo and "Greggio USA" in testo and "+5,0%" not in testo and "Uranio" in testo
    assert not re.search(r"\bnan\b", testo.lower())
