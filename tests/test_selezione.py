import json

import numpy as np
import pandas as pd

from desk import selezione as sel


def _scrivi(cartella, nome, r, b):
    idx = pd.date_range("2010-01-01", periods=len(r), freq="W-FRI")
    curva = {"date": [str(d.date()) for d in idx], "strategia": list((1 + pd.Series(r)).cumprod()),
             "confronto": list((1 + pd.Series(b)).cumprod())}
    (cartella / f"{nome}.json").write_text(json.dumps({"curva_fuori_campione": curva}))


def test_la_scelta_usa_solo_il_passato(tmp_path):
    rng = np.random.default_rng(1)
    n = 52 * 8
    buona_poi_morta = np.r_[rng.normal(0.004, 0.01, 52 * 4), rng.normal(-0.004, 0.01, 52 * 4)]
    morta_poi_buona = np.r_[rng.normal(-0.004, 0.01, 52 * 4), rng.normal(0.004, 0.01, 52 * 4)]
    piatto = rng.normal(0.0005, 0.02, n)
    _scrivi(tmp_path, "a", buona_poi_morta, piatto)
    _scrivi(tmp_path, "b", morta_poi_buona, piatto)
    ret, conf = sel.carica_curve(tmp_path)
    wf, scelte = sel.selezione_walk_forward(ret, conf, dal=2014)
    assert "a" in scelte[2014] and "b" not in scelte[2014]  # nel 2014 si vede solo il passato buono di «a»
    poi = sel.col_senno_di_poi(ret, ["b"])  # oggi sceglieremmo «b»
    assert sel.riassunto(wf[wf.index >= "2014-01-01"])["sharpe"] < sel.riassunto(poi[poi.index >= "2014-01-01"])["sharpe"]
