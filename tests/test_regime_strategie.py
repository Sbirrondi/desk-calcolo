"""B-017. Tutte le serie e le risposte del cockpit sono fittizie."""

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import fonti_esterne
from desk.cli import main


def _cockpit(dati, settimane, ultimo="2026-12-11"):
    file = dati / "cruscotto" / "cockpit.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"meta": {"ultimo_dato": ultimo},
                                "storia": [{"d": str(d), "st": s} for d, s in settimane]}))
    return file


def test_venerdi_strettamente_precedente_niente_buchi_riempiti_o_settimana_aperta(tmp_path):
    _cockpit(tmp_path, [("2026-10-30", "RISK-ON PIENO"), ("2026-11-06", "DIFENSIVO"),
                        ("2026-11-13", "sconosciuto"), ("2026-11-27", "NEUTRALE / LATERALE"),
                        ("2026-12-04", "COSTRUTTIVO"), ("2026-12-11", "STRESS / RISK-OFF")], "2026-12-10")
    regimi = bt.carica_regimi(tmp_path)
    idx = pd.to_datetime(["2026-10-30", "2026-11-06", "2026-11-09", "2026-11-16", "2026-11-23",
                          "2026-11-30", "2026-12-07", "2026-12-08", "2026-12-14"])
    r = pd.Series(np.arange(len(idx)) / 10000, index=idx)
    p = bt.per_regime(r, r.drop(idx[7]), regimi)
    g = p["gruppi"]
    assert p["ultimo_dato"] == "2026-12-10"
    assert p["non_classificati"] == 5  # prima del primo dato, ignoto, buco, confronto assente, settimana aperta
    assert g["rialzo"]["giorni"] == 2 and g["rialzo"]["media_bps"] == pytest.approx(3.5)
    assert g["neutro"]["media_bps"] == pytest.approx(5)
    assert g["stress"]["media_bps"] == pytest.approx(2)
    assert g["stress"]["sharpe"] is None and p["favorevole_solo_in"] is None
    json.dumps(p, allow_nan=False)


def test_segnala_solo_un_regime_se_tutti_valutabili_e_confronto_superato(tmp_path):
    settimane = pd.date_range("2023-01-06", periods=36, freq="W-FRI")
    stati = ["COSTRUTTIVO", "NEUTRALE / LATERALE", "STRESS / RISK-OFF"]
    _cockpit(tmp_path, zip(settimane.date, np.repeat(stati, 12)))
    regimi = bt.carica_regimi(tmp_path)
    idx = pd.bdate_range("2023-01-09", periods=180)
    rumore = pd.Series([-.01, .01] * 90, index=idx)
    r = rumore + np.repeat([.002, -.001, .001], 60)
    confronto = rumore + np.repeat([.001, 0, .002], 60)
    p = bt.per_regime(r, confronto, regimi)
    assert p["favorevole_solo_in"] == "rialzo"
    assert p["gruppi"]["stress"]["sharpe_confronto"] > p["gruppi"]["stress"]["sharpe"] > 0.5
    assert "solo in rialzo" in bt.sezione_regimi(p)
    assert bt.per_regime(r.iloc[:-1], confronto, regimi)["favorevole_solo_in"] is None
    assert bt.per_regime(r, rumore, regimi)["favorevole_solo_in"] is None
    assert bt.per_regime(r, rumore * 0, regimi)["favorevole_solo_in"] is None
    # Anche un valore costante non nullo può dare una deviazione standard spuria per arrotondamento.
    costante = pd.Series(np.repeat([.01, -.01, -.01], 60), index=idx)
    assert bt.per_regime(costante, confronto, regimi)["gruppi"]["rialzo"]["sharpe"] is None
    assert bt.per_regime(r, costante, regimi)["gruppi"]["stress"]["sharpe_confronto"] is None


def test_cockpit_facoltativo_e_ripiego_locale(tmp_path, monkeypatch):
    def assente(*args):
        raise OSError("rete assente")

    monkeypatch.setattr(fonti_esterne, "_scarica", assente)
    assert bt.carica_regimi(tmp_path, scarica=True) is None
    file = _cockpit(tmp_path, [("2026-12-11", "DIFENSIVO")])
    assert bt.carica_regimi(tmp_path, scarica=True) == bt.carica_regimi(tmp_path)
    monkeypatch.setattr(fonti_esterne, "_scarica", lambda *args: file.read_bytes())
    assert bt.carica_regimi(tmp_path / "altra", scarica=True) == bt.carica_regimi(tmp_path)
    file.write_text("{")
    assert bt.carica_regimi(tmp_path) is None


def test_dato_illeggibile_o_contraddittorio_esclude_solo_quella_settimana(tmp_path):
    _cockpit(tmp_path, [("2026-11-27", "DIFENSIVO"), ("data mancante", "COSTRUTTIVO"),
                        ("2026-12-11", "COSTRUTTIVO"), ("2026-12-11", "DIFENSIVO")])
    assert bt.carica_regimi(tmp_path).settimane == {date(2026, 11, 27): "stress"}


def test_orarie_una_seduta_per_giorno_e_stesso_verdetto(tmp_path):
    giorni = pd.bdate_range("2023-01-02", periods=500)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=h) for d in giorni for h in (10, 11)])
    c = pd.Series(100 * np.cumprod(1 + np.random.default_rng(42).normal(.001, .01, len(idx))), index=idx)
    s = bt.Strategia("X", "momento", parametri={"finestra": 30, "salto": 0}, barre="ora")
    _cockpit(tmp_path, [(d, "COSTRUTTIVO") for d in giorni[4::5].date])
    a, b = bt.esamina(c, s), bt.esamina(c, s, regimi=bt.carica_regimi(tmp_path))
    assert a["per_regime"]["non_classificati"] == a["fuori_campione"]["giorni"]
    assert b["per_regime"]["gruppi"]["rialzo"]["giorni"] == b["fuori_campione"]["giorni"] < len(giorni)
    assert b["per_regime"]["gruppi"]["rialzo"]["sharpe"] == pytest.approx(b["fuori_campione"]["sharpe"])
    assert a["verdetto"] == b["verdetto"] and a["scelte_walk_forward"] == b["scelte_walk_forward"]
    assert a["curva_fuori_campione"] == b["curva_fuori_campione"]


def test_orarie_confronto_solo_sulle_barre_fuori_campione(tmp_path):
    giorni = pd.bdate_range("2023-01-02", periods=503)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=h) for d in giorni for h in (10, 11)])
    rendimenti = np.random.default_rng(42).normal(.001, .01, len(idx))
    rendimenti[200] = .20  # mattina ancora in campione, prima barra fuori campione alla sera
    c = pd.Series(100 * np.cumprod(1 + rendimenti), index=idx)
    s = bt.Strategia("X", "compra_e_tieni", barre="ora", costi_bps=0)
    _cockpit(tmp_path, [(d, "COSTRUTTIVO") for d in giorni[4::5].date])
    e = bt.esamina(c, s, regimi=bt.carica_regimi(tmp_path))
    g = e["per_regime"]["gruppi"]["rialzo"]
    assert g["sharpe_confronto"] == pytest.approx(g["sharpe"])


def test_cli_csv_tutti_i_verdetti_con_lo_stesso_cockpit_locale(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    monkeypatch.setattr(fonti_esterne, "_scarica", lambda *a: pytest.fail("rete con --csv"))
    giorni = pd.bdate_range("2015-01-05", periods=1300)
    _cockpit(tmp_path / "dati", [(d, "DIFENSIVO") for d in giorni[4::5].date])
    rng = np.random.default_rng(8)
    for titolo in ["AAA", "BBB"]:
        c = 100 * np.cumprod(1 + rng.normal(.0005, .01, len(giorni)))
        pd.DataFrame({"Date": giorni, "Close": c}).to_csv(tmp_path / f"{titolo}.csv", index=False)
    for nome, blocco in [("uno", "ticker: AAA\nregola: momento"),
                         ("due", "universo: [AAA, BBB]\nregola: tendenza"),
                         ("insieme", "componenti: [uno.md, due.md]")]:
        file = tmp_path / f"{nome}.md"
        file.write_text(f"```backtest\n{blocco}\n```\n")
        csv = tmp_path / "AAA.csv" if nome == "uno" else tmp_path
        assert main(["backtest", str(file), "--csv", str(csv)]) == 0
        e = json.loads((tmp_path / "dati" / "backtest" / f"{nome}.json").read_text())
        g = e["per_regime"]["gruppi"]["stress"]
        assert g["giorni"] == e["fuori_campione"]["giorni"]
        assert g["sharpe_confronto"] == pytest.approx(e["compra_e_tieni_stesso_periodo"]["sharpe"])
        md = file.read_text()
        assert "| Rialzo | Neutro | Stress |" in md and "ricostruit" in md
        assert md.count("**Verdetto:") == 1
