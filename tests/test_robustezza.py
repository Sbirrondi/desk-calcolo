import json
from datetime import date

import numpy as np
import pandas as pd

from desk import backtest as bt
from desk import portafogli as pf
from desk import robustezza as rb


def test_vicini_interi_e_decimali():
    v = rb.vicini({"veloce": 10, "soglia": 0.5, "nome": "x", "attivo": True})
    assert {"veloce": 8, "soglia": 0.5, "nome": "x", "attivo": True} in v
    assert {"veloce": 12, "soglia": 0.5, "nome": "x", "attivo": True} in v
    assert {"veloce": 10, "soglia": 0.45, "nome": "x", "attivo": True} in v
    assert len(v) == 4


def _prezzi(seme=0, n=2000):
    rng = np.random.default_rng(seme)
    idx = pd.bdate_range("2015-01-01", periods=n)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n))), index=idx)


def test_esame_un_titolo_e_multi_e_sezione(tmp_path):
    s = bt.Strategia(ticker="SPY", regola="incrocio_medie", prove={"veloce": [10, 20], "lenta": [100]},
                     costi_bps=5)
    e = rb.esamina(_prezzi(), s, {"veloce": 10, "lenta": 100}, tentativi_desk=50)
    assert len(e["sottoperiodi"]) == 3 and len(e["vicini"]) == 4
    assert e["esito"] in ("solida", "fragile") and e["tentativi_desk"] == 50
    assert e["sharpe_costi_doppi"] <= e["sharpe_fuori_campione"] + 1e-9
    m = pf.StrategiaMulti(universo=["AAA", "BBB"], regola="tendenza", parametri={"vol_finestra": 20, "ribilancio": 5},
                          prove={"finestra": [60, 120]})
    c = pd.DataFrame({"AAA": _prezzi(1), "BBB": _prezzi(2)})
    em = rb.esamina(c, m, {"finestra": 60, "vol_finestra": 20, "ribilancio": 5}, tentativi_desk=50)
    assert len(em["vicini"]) == 6
    f = tmp_path / "x.md"
    f.write_text("# X\n\n## Backtest (2026-12-01)\n\nok\n", encoding="utf-8")
    rb.scrivi_nel_file(f, e, date(2026, 12, 13))
    rb.scrivi_nel_file(f, e, date(2026, 12, 14))
    t = f.read_text(encoding="utf-8")
    assert t.count("## Robustezza") == 1 and "2026-12-14" in t and "## Backtest" in t


def test_registro_varianti(tmp_path):
    strat = tmp_path / "idee" / "strategie"
    strat.mkdir(parents=True)
    (strat / "a.md").write_text("```backtest\nticker: SPY\nregola: incrocio_medie\nprove: {veloce: [5, 10], lenta: [50]}\n```\n")
    (strat / "b.md").write_text("```backtest\ncomponenti: [a.md, a.md]\n```\n")
    dati = tmp_path / "dati"
    reg = rb.aggiorna_registro(dati, strat, date(2026, 12, 13))
    assert reg["totale"] == 2
    reg = rb.aggiorna_registro(dati, strat, date(2026, 12, 13), {"a": 4})
    assert reg["totale"] == 6 and reg["storia"] == [{"data": "2026-12-13", "totale": 6}]
    salvato = json.loads((dati / "backtest" / "registro_varianti.json").read_text())
    assert salvato["file"]["a"] == {"combinazioni": 2, "vicini": 4}


# ---------------------------------------------------------------- B-031 costo di pareggio

def test_pareggio_esatto_su_serie_nota():
    # 4 barre con +1% lordo e una sola unità scambiata: il composto si azzera a 1,01^4 - 1 sul primo giorno
    lordi = pd.Series([0.01] * 4)
    rot = pd.Series([1.0, 0, 0, 0])
    p = rb.costo_di_pareggio(lordi, rot)
    assert p["caso"] == "pareggio"
    netti = lordi - rot * p["bps"] / 10_000
    assert abs((1 + netti).prod() - 1) < 1e-9
    # con due cambi da una unità il pareggio sta tra 0 e il caso con un cambio
    p2 = rb.costo_di_pareggio(lordi, pd.Series([1.0, 0, 0, 1.0]))
    assert 0 < p2["bps"] < p["bps"]


def test_pareggio_casi_separati():
    assert rb.costo_di_pareggio(pd.Series([-0.01, 0.005]), pd.Series([1.0, 1.0]))["caso"] == "in_perdita_senza_costi"
    senza = rb.costo_di_pareggio(pd.Series([0.01, 0.01]), pd.Series([0.0, 0.0]))
    assert senza == {"caso": "senza_rotazione", "bps": None}
    assert rb.costo_di_pareggio(pd.Series([], dtype=float), pd.Series([], dtype=float))["caso"] == "senza_dati"


def test_lordi_e_rotazione_riproducono_la_walk_forward():
    s = bt.Strategia(ticker="SPY", regola="incrocio_medie", prove={"veloce": [10, 20], "lenta": [100]}, costi_bps=7)
    c = _prezzi(3)
    r, _, scelte = bt.walk_forward(c, s)
    lordi, rot = rb.lordi_e_rotazione(c, s, scelte)
    assert lordi.index.equals(r.index)
    assert np.allclose(lordi - rot * 7 / 10_000, r)
    assert rot.sum() > 0 and (rot >= 0).all()


def test_robustezza_riporta_il_pareggio(tmp_path):
    s = bt.Strategia(ticker="SPY", regola="incrocio_medie", prove={"veloce": [10, 20], "lenta": [100]}, costi_bps=5)
    e = rb.esamina(_prezzi(), s, {"veloce": 10, "lenta": 100}, tentativi_desk=50)
    p = e["costo_di_pareggio"]
    assert p["caso"] in ("pareggio", "in_perdita_senza_costi", "senza_rotazione")
    assert "Costo di pareggio" in rb.sezione(e, date(2026, 12, 16))
    m = pf.StrategiaMulti(universo=["AAA", "BBB"], regola="tendenza", parametri={"vol_finestra": 20, "ribilancio": 5},
                          prove={"finestra": [60, 120]})
    c = pd.DataFrame({"AAA": _prezzi(1), "BBB": _prezzi(2)})
    em = rb.esamina(c, m, {"finestra": 60, "vol_finestra": 20, "ribilancio": 5}, tentativi_desk=50)
    assert em["costo_di_pareggio"]["caso"] in ("pareggio", "in_perdita_senza_costi", "senza_rotazione")
    assert "Costo di pareggio" in rb.sezione(em, date(2026, 12, 16))
    assert "non calcolato" not in rb.sezione(em, date(2026, 12, 16))


def test_sezione_pareggio_in_italiano():
    riga = rb.riga_pareggio({"caso": "pareggio", "bps": 27.594}, 5)
    assert "27,59 pb" in riga and "5 pb" in riga and "5,5 volte" in riga
    assert "già in perdita" in rb.riga_pareggio({"caso": "in_perdita_senza_costi", "bps": None}, 5)
