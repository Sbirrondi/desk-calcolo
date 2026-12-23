"""Sensore del rischio geopolitico (indice GPR). Dati finti, nessuna rete."""
from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd

from desk import geopolitica as gp


def _tabella(finale=1.0, giorni=400, colonna_giorno="DAY"):
    g = pd.date_range("2025-11-01", periods=giorni, freq="D")
    base = np.full(giorni, 100.0)
    base[-7:] *= finale
    df = pd.DataFrame({"GPRD": base, "GPRD_ACT": base * 0.5, "GPRD_THREAT": base * 0.6})
    if colonna_giorno == "DAY":
        df.insert(0, "DAY", [int(x.strftime("%Y%m%d")) for x in g])
    else:
        df.insert(0, "date", g)
    return df


def test_link_dalla_pagina():
    html = '<a href="gpr_files/data_gpr_export.xls">m</a> <a href="gpr_files/data_gpr_daily_recent_20261221.xls">d</a>'
    assert gp.link_giornaliero(html) == "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent_20261221.xls"
    assert gp.link_giornaliero("<a href='x.pdf'>") is None


def test_legge_le_due_forme_del_giorno():
    for c in ("DAY", "date"):
        t = gp.leggi_tabella(_tabella(colonna_giorno=c))
        assert list(t.columns) == ["totale", "atti", "minacce"] and t.index[-1] == pd.Timestamp("2026-12-05")


def test_stato_e_data_del_dato_in_vista():
    t = gp.leggi_tabella(_tabella(finale=1.6))
    e = gp.calcola(t, date(2026, 12, 23))
    assert e["stato"] == "sale" and e["dato_del"] == "2026-12-05" and e["giorni_dal_dato"] == 18 and e["vecchio"]
    assert e["voci"]["totale"]["percentile_1a"] == 100
    assert gp.calcola(gp.leggi_tabella(_tabella(finale=0.5)), date(2026, 12, 6))["stato"] == "scende"
    assert gp.calcola(gp.leggi_tabella(_tabella()), date(2026, 12, 6))["stato"] == "stabile"
    md = gp.in_markdown(e)
    assert "Dato del 05/12/2026" in md and "dato vecchio" in md and "esce il lunedì" in md


def test_legame_con_le_idee_solo_attive():
    e = gp.calcola(gp.leggi_tabella(_tabella(finale=1.6)), date(2026, 12, 7))
    idee = {"a": {"se_sale": "contro", "premessa": "p"}, "b": {"se_sale": "a favore"}, "chiusa": {}}
    gp.collega(e, idee, {"a", "b"})
    assert [(l["idea"], l["effetto"]) for l in e["legami"]] == [("a", "contro"), ("b", "a favore")]
    assert "dato del 05/12/2026" in e["riga_brief"] and "Contro le idee: a." in e["riga_brief"]
    giu = gp.calcola(gp.leggi_tabella(_tabella(finale=0.5)), date(2026, 12, 7))
    gp.collega(giu, idee, {"a"})
    assert giu["legami"][0]["effetto"] == "a favore"


def test_raccogli_scrive_e_non_si_ferma_se_la_fonte_cade(tmp_path):
    config = SimpleNamespace(cartella_dati=tmp_path, dati={"geopolitica": {"soglia_sale": 1.1, "idee": {}}})
    e = gp.raccogli(config, date(2026, 12, 7), scarica=lambda: gp.leggi_tabella(_tabella(finale=1.15)))
    assert e["stato"] == "sale" and json.loads((tmp_path / "geopolitica" / "ultimo.json").read_text())["dato_del"]

    def cade():
        raise OSError("403")
    e = gp.raccogli(config, date(2026, 12, 7), scarica=cade)
    assert e["errore"] == "403" and "non disponibile" in (tmp_path / "geopolitica" / "ultimo.md").read_text()
