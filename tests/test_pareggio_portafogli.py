"""B-033, costo di pareggio sul percorso realmente scelto dalla walk-forward."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import portafogli as pf
from desk import robustezza as rb


def test_pareggio_esatto_al_primo_ribilanciamento_fuori_campione(monkeypatch):
    # Ultimo giorno di allenamento: il 50/50 diventa 60/40. Al rientro sui pesi
    # obiettivo 70/30 scambio il 20%. Poi i titoli guadagnano l'1% e restano fermi.
    def regola(c):
        return pd.DataFrame({"A": [.5] + [.7] * (len(c) - 1), "B": [.5] + [.3] * (len(c) - 1)}, index=c.index)

    monkeypatch.setitem(pf.REGOLE_MULTI, "finta", regola)
    c = pd.DataFrame({"A": [100, 120] + [121.2] * 8, "B": [100, 80] + [80.8] * 8},
                     index=pd.bdate_range("2026-01-05", periods=10))
    s = pf.StrategiaMulti(list(c), "finta", costi_bps=10)
    esame = rb.esamina(c, s, {}, tentativi_desk=1)
    p = esame["costo_di_pareggio"]
    assert p["caso"] == "pareggio"
    assert p["bps"] == pytest.approx(500)
    assert "500,00 pb" in rb.sezione(esame, date(2026, 12, 16))
    s.costi_bps = p["bps"]
    r, _, _, _ = pf.walk_forward_multi(c, s)
    assert (1 + r).prod() == pytest.approx(1)


def test_pesi_variabili_corti_e_liquidita(monkeypatch):
    # La prima barra sposta i pesi da +50/-25 a +60/-20 su 115.
    # Per passare a +40/+30 si vendono 14 e si comprano 54,5 su 115.
    def regola(c):
        return pd.DataFrame({"A": [.5, .4, .4], "B": [-.25, .3, .3]}, index=c.index)

    monkeypatch.setitem(pf.REGOLE_MULTI, "finta", regola)
    c = pd.DataFrame({"A": [100, 120, 120], "B": [100, 80, 80]}, index=pd.bdate_range("2026-01-05", periods=3))
    s = pf.StrategiaMulti(list(c), "finta", direzione="long_short", costi_bps=10)
    r, _, _ = pf.rendimenti_multi(c, s, {})
    assert r.to_numpy() == pytest.approx([.15 - .75 * .001, -(.14 + .545) / 1.15 * .001])


def test_rotazione_uscita_a_tempo_sul_raccordo_e_nessun_rientro():
    c = pd.DataFrame({"A": [100, 100, 120] + [120] * 7, "B": [100, 100, 80] + [80] * 7},
                     index=pd.bdate_range("2026-01-05", periods=10))
    s = pf.StrategiaMulti(list(c), "pesi_uguali", sedute_max=2)
    sim, _ = pf.walk_forward_multi_dettaglio(c, s)
    assert sim.rotazione.to_numpy() == pytest.approx([0, 1, 0, 0, 0, 0, 0, 0])
    assert sim.netti.to_numpy() == pytest.approx(sim.lordi - sim.rotazione * .001)


def test_overnight_pareggio_sui_due_lati_e_aperture():
    giorni = pd.bdate_range("2026-01-05", periods=10)
    ore = [g + pd.Timedelta(hours=h, minutes=30) for g in giorni for h in (9, 15)]
    c = pd.DataFrame(100., columns=["A", "B"], index=ore)
    s = pf.StrategiaMulti(list(c), "overnight", barre="ora")
    s.aperture = c * 1.01
    esame = rb.esamina(c, s, {}, tentativi_desk=1)
    assert esame["costo_di_pareggio"]["bps"] == pytest.approx(50)


def test_rotazione_piccolissima_non_genera_un_pareggio_fittizio():
    # Stessi rendimenti su tre titoli. Arrotondare i terzi può simulare uno scambio.
    prezzi = 100 * np.cumprod(1 + np.linspace(.001, .01, 50))
    c = pd.DataFrame({x: prezzi for x in "ABC"}, index=pd.bdate_range("2026-01-05", periods=50))
    s = pf.StrategiaMulti(list(c), "pesi_uguali")
    assert rb.esamina(c, s, {}, tentativi_desk=1)["costo_di_pareggio"]["caso"] == "senza_rotazione"


def test_rotazione_ridotta_non_tronca_la_radice():
    # Una sola correzione di un milionesimo del patrimonio richiede costi
    # irrealistici per azzerare il risultato, ma la soglia deve azzerarlo davvero.
    p = rb.costo_di_pareggio(pd.Series([.01]), pd.Series([1e-6]))
    assert p["bps"] == pytest.approx(1e8)


def test_rotazione_annua_include_il_raccordo_con_il_primo_blocco():
    n = 1000
    c = pd.DataFrame(100., columns=["A", "B"], index=pd.bdate_range("2018-01-01", periods=n))
    c.iloc[199:] = [120., 80.]
    s = pf.StrategiaMulti(list(c), "pesi_uguali")
    esame = pf.esamina_multi(c, s)
    assert esame["fuori_campione"]["rotazione_annua"] == pytest.approx(.2 * pf.GIORNI / 800)


def test_patrimonio_azzerato_non_produce_pesi_fittizi():
    c = pd.DataFrame({"A": [100, 0, 100], "B": [100, 0, 100]}, index=pd.bdate_range("2026-01-05", periods=3))
    with pytest.raises(ValueError, match="Patrimonio"):
        pf.rendimenti_multi(c, pf.StrategiaMulti(list(c), "pesi_uguali"), {})
