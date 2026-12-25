"""Prova delle distribuzioni di azioni già quotate: conti su prezzi finti, nessuna rete."""
import pandas as pd
import pytest
import yaml

from desk import distribuzioni_quotate as dq

GIORNI = pd.bdate_range("2020-01-01", periods=300)


def test_eccesso_conta_le_sedute_dalla_consegna():
    p = pd.Series(100.0, index=GIORNI)
    p.iloc[110:] = 90.0
    piatto = pd.Series(50.0, index=GIORNI)
    assert dq.eccesso(p, piatto, GIORNI[100], -10, 10) == pytest.approx(-0.10)
    assert dq.eccesso(p, piatto, GIORNI[100], -10, 9) == pytest.approx(0.0)


def test_eccesso_toglie_la_borsa_e_salta_i_buchi():
    p = pd.Series(range(100, 400), index=GIORNI, dtype=float)
    assert dq.eccesso(p, p * 2, GIORNI[100], 20, 120) == pytest.approx(0.0)
    assert dq.eccesso(p, p, GIORNI[250], 20, 120) == "finestra non ancora chiusa"
    assert dq.eccesso(p, p, GIORNI[0] - pd.Timedelta(days=60), 20, 120) == "titolo senza prezzi alla consegna"
    assert dq.eccesso(p, p.iloc[200:], GIORNI[100], 20, 40) == "indice senza prezzi in quei giorni"


def test_la_pressione_guadagna_quando_il_titolo_scende():
    righe = [{"consegna": f"20{a}-0{m}-01", "A_pressione": -0.05 - m / 1000} for a in range(10, 20) for m in range(1, 5)]
    s = dq.sintesi(righe, "A_pressione")
    assert s["eventi"] == 40 and s["verdetto"] == "passa" and s["media_netta"] > 0.04
    assert dq.sintesi([{**r, "A_pressione": 0.05} for r in righe], "A_pressione")["verdetto"] == "no"


def test_un_caso_escluso_resta_in_elenco_ma_non_nelle_medie():
    prezzi = pd.DataFrame({"X": pd.Series(range(100, 400), index=GIORNI, dtype=float), "I": 50.0})
    caso = {"simbolo": "X", "da": "Y", "consegna": GIORNI[100].date(), "quota": 20, "indice": "US"}
    out = dq.calcola(prezzi, {"indici": {"US": "I"}, "eventi": [caso, {**caso, "esclusa": "aumento di capitale"}]})
    assert len(out["eventi"]) == 2 and out["eventi"][1]["B_rimbalzo"] is not None
    assert out["sintesi"]["B_rimbalzo"]["eventi"] == 1


def test_elenco_leggibile_e_senza_doppioni():
    c = yaml.safe_load(dq.CONFIG.read_text(encoding="utf-8"))
    chiavi = [(e["simbolo"], e["consegna"]) for e in c["eventi"]]
    assert len(chiavi) == len(set(chiavi)) == 37
    assert all(e["indice"] in c["indici"] and e["quota"] >= 10 for e in c["eventi"])
