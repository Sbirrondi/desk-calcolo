"""B-178. Ampiezza europea come segnale e filtro della rotazione, dati finti."""

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf
from desk.ampiezza_storica import PANIERI, quota_sopra_media

G = pd.bdate_range("2020-01-01", periods=400)


def test_quota_dei_titoli_sopra_la_media():
    su, giu = pd.Series(np.linspace(50, 150, 400), G), pd.Series(np.linspace(150, 50, 400), G)
    q = quota_sopra_media({"A": su, "B": su, "C": su, "D": giu}, media=200, minimo=4)
    assert q.index[0] == G[199]          # prima manca la media
    assert (q == 75).all()


def test_un_titolo_giovane_entra_solo_con_la_sua_media_e_il_minimo_vale():
    su, giu = pd.Series(np.linspace(50, 150, 400), G), pd.Series(np.linspace(150, 50, 400), G)
    q = quota_sopra_media({"A": su, "B": giu.iloc[100:]}, media=200, minimo=1)
    assert q[G[298]] == 100 and q[G[299]] == 50
    assert quota_sopra_media({"A": su, "B": giu.iloc[100:]}, media=200, minimo=2).index[0] == G[299]


def test_il_segnale_non_guarda_avanti():
    rng = np.random.default_rng(7)
    d = {t: pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 400))), G) for t in "ABCDE"}
    intera = quota_sopra_media(d, minimo=3)
    tagliata = quota_sopra_media({t: s.iloc[:300] for t, s in d.items()}, minimo=3)
    pd.testing.assert_series_equal(intera.loc[:G[299]], tagliata, check_freq=False)


def _universo(ampiezza):
    c = pd.DataFrame({"X": np.linspace(100, 200, 400), "Y": np.linspace(100, 150, 400), "Z": 100.0,
                      "W": np.linspace(100, 80, 400)}, index=G)
    c["ampiezza:EUROZONA"] = ampiezza
    return c


def test_il_filtro_si_decide_al_ribilancio():
    a = np.full(400, 80.0)
    a[300:] = 30.0
    par = dict(finestra=126, salto=21, primi=2, ribilancio=21)
    c = _universo(a)
    p, base = pf.momento_ampiezza(c, **par), pf.momento_relativo(c.drop(columns="ampiezza:EUROZONA"), **par)
    quando = [i for i in range(126, 400, 21)]
    primo_dopo = next(i for i in quando if i >= 300)
    prima = p.iloc[126:primo_dopo]
    pd.testing.assert_frame_equal(prima[list("XYZW")], base.iloc[126:primo_dopo])
    assert (p.iloc[primo_dopo:] == 0).all().all()      # liquidità dal ribilancio, non dal giorno del segnale
    assert (p["ampiezza:EUROZONA"].dropna() == 0).all()


def test_soglia_esclusa_e_universo_controllato():
    p = pf.momento_ampiezza(_universo(np.full(400, 50.0)), finestra=126, primi=2)
    assert (p.dropna() == 0).all().all()               # investiti solo SOPRA il 50%
    with pytest.raises(ValueError):
        pf.momento_ampiezza(_universo(np.full(400, 80.0)).drop(columns="ampiezza:EUROZONA"))


def test_il_paniere_e_quello_della_scheda():
    from pathlib import Path

    testo = (Path(__file__).parents[1] / "idee/strategie/2026-12-14-momento-azioni-eurozona.md").read_text("utf-8")
    universo = testo.split("universo: [")[1].split("]")[0].split(", ")
    assert PANIERI["EUROZONA"] == universo
