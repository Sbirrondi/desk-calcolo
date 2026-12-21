"""B-180: quando i Treasury proteggono il Nasdaq. Serie finte, nessuna rete."""
from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from desk import cuscinetto as cu


def _chiusure(rend_settimana, base=100.0, dal="2020-01-03"):
    g = pd.date_range(dal, periods=len(rend_settimana) + 1, freq="W-FRI")
    return pd.Series(base * np.cumprod(np.r_[1.0, 1 + np.asarray(rend_settimana)]), index=g)


@pytest.fixture
def serie():
    """60 settimane in cui i bond vanno contro le azioni, poi 60 in cui vanno insieme."""
    a = np.random.default_rng(1).normal(0, 0.03, 120)
    b = np.r_[-0.4 * a[:60], 0.4 * a[60:]]
    return {"QQQ": _chiusure(a), "IEF": _chiusure(b), "TLT": _chiusure(2 * b), "EURUSD=X": _chiusure(np.zeros(120), 1.1)}


def test_correlazione_e_cambio_di_regime(serie):
    s = cu.settimane(serie, date(2030, 1, 1))
    r = cu.regimi(s, "IEF")
    assert r["corr_13"].iloc[59] == pytest.approx(-1) and r["corr_13"].iloc[-1] == pytest.approx(1)
    assert r["regime"].iloc[59] == "protegge" and r["regime"].iloc[-1] == "non protegge"
    e = cu.episodi(r["regime"])
    assert [x["regime"] for x in e] == ["protegge", "non protegge"]
    assert e[0]["settimane"] + e[1]["settimane"] == r["regime"].notna().sum()


def test_vicino_a_zero_resta_il_regime_di_prima():
    corr = pd.Series([np.nan, 0.1, -0.5, -0.1, 0.15, 0.3, 0.05])
    assert cu.stato(corr).tolist()[1:] == [None, "protegge", "protegge", "protegge", "non protegge", "non protegge"]


def test_settimana_in_corso_esclusa(serie):
    ultimo = serie["QQQ"].index[-1].date()
    assert len(cu.settimane(serie, ultimo)) == 119  # quel venerdì non è ancora chiuso
    assert len(cu.settimane(serie, date.fromordinal(ultimo.toordinal() + 1))) == 120


def test_cali_letti_col_regime_della_settimana_prima(serie):
    s = cu.settimane(serie, date(2030, 1, 1))
    r = cu.regimi(s, "IEF")
    c = cu.cali(s, r["regime"], "IEF", soglia=-0.03)
    atteso = [i for i in range(1, len(s)) if s["QQQ"].iloc[i] <= -0.03 and r["regime"].iloc[i - 1] == "protegge"]
    assert c["protegge"]["n"] == len(atteso)
    assert c["protegge"]["media_pct"] == pytest.approx(100 * s["IEF"].iloc[atteso].mean(), abs=0.01)
    assert c["non protegge"]["positivi_pct"] == 0


def test_in_euro_il_dollaro_entra_nel_rendimento(serie):
    fx = serie["EURUSD=X"].copy()
    fx.iloc[-1] *= 0.95  # euro giù del 5%: in euro il bond guadagna
    s = cu.settimane({**serie, "EURUSD=X": fx}, date(2030, 1, 1))
    assert s["IEF_eur"].iloc[-1] == pytest.approx((1 + s["IEF"].iloc[-1]) / 0.95 - 1)


def test_raccogli_riga_del_brief_solo_al_cambio(serie, tmp_path):
    c = SimpleNamespace(cartella_dati=tmp_path)
    cambio = cu.regimi(cu.settimane(serie, date(2030, 1, 1)), "IEF")["regime"]
    quando = next(i for i in range(61, 120) if cambio.iloc[i] != cambio.iloc[i - 1])
    fine = cambio.index[quando].date()
    e = cu.raccogli(c, date.fromordinal(fine.toordinal() + 3), lambda: serie)
    assert e["regime"] == "non protegge" and len(e["righe_brief"]) == 1
    dopo = cu.raccogli(c, date.fromordinal(fine.toordinal() + 10), lambda: serie)
    assert dopo["righe_brief"] == []
    assert json.loads((tmp_path / "cuscinetto" / "ultimo.json").read_text())["regime"] == "non protegge"
    assert "Treasury" in (tmp_path / "cuscinetto" / "ultimo.md").read_text()
