import json
import math
from datetime import date, timedelta

import pytest

from desk import divari_macro as dm


def _giorni(n, inizio="2004-01-01"):
    g, out = date.fromisoformat(inizio), []
    while len(out) < n:
        if g.weekday() < 5:
            out.append(g.isoformat())
        g += timedelta(days=1)
    return out


def test_obiettivo_unisce_le_due_serie_senza_sovrapporle():
    s = {"DFEDTAR": {"2008-12-14": 1.0, "2008-12-16": 1.0}, "DFEDTARU": {"2008-12-16": 0.25}}
    assert dm.obiettivo(s) == {"2008-12-14": 1.0, "2008-12-16": 0.25}


def test_stato_a_vuole_rialzo_recente_e_due_anni_sopra():
    s = {"DFEDTARU": {"2004-01-01": 1.0, "2004-06-30": 1.25, "2005-01-10": 1.0},
         "DGS2": {"2004-01-01": 2.0, "2004-07-20": 1.45, "2004-08-02": 1.5}}
    r = dm.stato_a(s, ["2004-05-03", "2004-06-30", "2004-07-20", "2004-08-02", "2004-10-08", "2004-10-11", "2005-01-10"])
    assert "2004-05-03" not in r                      # nessuna mossa prima: stato non definito
    assert r["2004-06-30"] is True
    assert r["2004-07-20"] is False                   # +0,20: sotto la soglia
    assert r["2004-08-02"] is True                    # +0,25 preciso
    assert r["2004-10-08"] is True and r["2004-10-11"] is False  # 100 giorni, poi 103
    assert r["2005-01-10"] is False                   # l'ultima mossa è un taglio


def test_episodi_non_si_sovrappongono():
    assert dm.episodi([0, 1, 24, 25, 26, 60], 25) == [0, 25, 60]


def test_prova_verso_conta_il_nostro_verso_senza_guardare_oltre_la_fine():
    g = _giorni(200)
    px = {d: 100 + i if i < 100 else 300 - i for i, d in enumerate(g)}
    stato = {d: i >= 100 for i, d in enumerate(g)}
    r = dm.prova_verso(px, stato, su=False)
    assert r["frequenza"] == 1.0 and r["n"] == 3      # 100, 125, 150: da 175 l'esito non è ancora noto
    assert r["frequenza_tutte"] < 0.7
    assert r["rendimento_stato"]["media"] < 0


def test_premio_straddle_vicino_alla_regola_pratica():
    assert dm.premio_straddle(16) == pytest.approx(0.8 * 0.16 * math.sqrt(25 / 252), rel=0.01)


def test_vol_vista_e_prove_volatilita():
    g = _giorni(600)
    px, p = {}, 100.0
    for i, d in enumerate(g):
        p *= 1.02 if i % 2 else 1 / 1.02              # circa 31 punti di volatilità, sempre
        px[d] = p
    vix = {d: 20.0 for d in g}
    r = dm.prove_volatilita(px, vix)
    assert dm.vol_vista(list(px.values()), 100) == pytest.approx(31.4, abs=0.5)
    assert r["B1"]["frequenza"] == 1.0 and r["B1"]["n"] == len(range(21, 579, 25))
    assert r["C1"]["n"] == 0                          # il VIX non crolla mai


def test_promossa_vuole_tutte_le_condizioni():
    base = {"n": 40, "t": 2.6, "differenza": 0.2, "frequenza_tutte": 0.4, "prima_meta": 0.6, "seconda_meta": 0.55}
    assert dm.promossa(base, 0.115)
    for k, v in (("n", 20), ("t", 2.0), ("differenza", 0.1), ("seconda_meta", 0.39)):
        assert not dm.promossa({**base, k: v}, 0.115)


def test_main_prova_legge_e_scrive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    g = _giorni(700)
    px = {d: 100 + 5 * math.sin(i / 9) for i, d in enumerate(g)}
    s = {"SPX": px, "DXY": px, "JPY": px, "RAME": px, "VIX": {d: 15 + 3 * math.cos(i / 9) for i, d in enumerate(g)},
         "DGS2": {g[0]: 3.0}, "DFEDTARU": {g[0]: 1.0, g[50]: 1.25, g[400]: 1.5}}
    (tmp_path / "dati/divari_macro").mkdir(parents=True)
    (tmp_path / "dati/divari_macro/serie.json").write_text(json.dumps({"creato": "x", "serie": s, "errori": {}}))
    assert dm.main(["prova"]) == 0
    e = json.loads((tmp_path / "dati/divari_macro/esito.json").read_text())
    assert set(e["prove"]) == {"A1", "A2", "A3", "A4", "B1", "C1"} and e["oggi"]["data"] == g[-1]
