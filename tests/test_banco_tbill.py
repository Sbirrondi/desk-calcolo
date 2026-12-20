"""B-043. Tutte le osservazioni e tutti i tassi sono sintetici."""

import numpy as np
import pandas as pd
import pytest

from desk import banco_prova as motore
from desk import banco_strategie as strategie


def test_replica_del_tbill_non_genera_extra_rendimento(monkeypatch):
    giorni = pd.bdate_range("2014-01-02", periods=1550)
    dtb3 = pd.Series(5., index=pd.bdate_range("2013-12-01", giorni[-1]))
    px = pd.Series(100 * (1.05**(1/252))**np.arange(len(giorni)), index=giorni)
    caso = strategie.configura("compra_e_tieni", "A", "giorno", {"A": px}, {})
    monkeypatch.setattr(motore, "COSTI_PB", 0)
    prova = motore.prova(caso, dtb3=dtb3)
    assert prova["tbill"]["annuo_eccesso"] == pytest.approx(0, abs=1e-12)
    assert prova["tbill"]["vantaggio_passivo"] == pytest.approx(0)
    assert prova["tbill"]["stat"]["sharpe"] is None


def test_compone_solo_le_sedute_reali_di_ogni_settimana():
    indice = pd.to_datetime(["2025-01-03", "2025-01-10", "2025-01-17"])
    sedute = pd.bdate_range("2025-01-01", "2025-01-17").difference(pd.to_datetime(["2025-01-09"]))
    dtb3 = pd.Series(5., index=pd.bdate_range("2024-12-01", "2025-01-17"))
    r = motore.tassi_banco(indice, "settimana", dtb3, sedute)
    assert r.iloc[1] == pytest.approx(1.05**(4/252)-1)
    assert r.iloc[2] == pytest.approx(1.05**(5/252)-1)
    assert motore.tassi_banco(indice, "settimana", dtb3, None) is None


def test_tasso_gia_noto_una_sola_volta_per_seduta_e_cambio_euro():
    ore = pd.to_datetime(["2025-02-03 09:30", "2025-02-03 10:30", "2025-02-04 09:30"])
    dtb3 = pd.Series([5., 8., 10.], index=pd.to_datetime(["2025-01-31", "2025-02-03", "2025-02-04"]))
    assert motore.tassi_banco(ore, "ora", dtb3).to_list() == pytest.approx(
        [1.05**(1/252)-1, 0, 1.08**(1/252)-1])
    cambio = pd.Series([1., 1.1, 1.2], index=dtb3.index)
    r = motore.tassi_banco(dtb3.index[1:], "giorno", dtb3, cambio=cambio)
    assert r.to_list() == pytest.approx([1.05**(1/252)/1.1-1, 1.08**(1/252)*1.1/1.2-1])


def test_senza_storico_non_vale_zero_e_non_si_cambia_la_selezione():
    giorni = pd.bdate_range("2014-01-02", periods=1550)
    px = pd.Series(100*np.exp(np.sin(np.arange(1550)/17)*.2), index=giorni)
    caso = strategie.configura("sopra_media", "A", "giorno", {"A": px}, {})
    a = motore.prova(caso)
    b = motore.prova(caso, dtb3=pd.Series(5., index=giorni[-60:]))
    c = motore.prova(caso, dtb3=pd.Series(5., index=giorni))
    assert a["tbill"] is None and b["tbill"] is None
    assert a["finestre"] == b["finestre"] == c["finestre"]
    assert c["tbill"]["annuo"] > c["annuo"]
    assert c["tbill"]["annuo_tasso"] == pytest.approx(.05)
    assert len(c["tbill"]["prove_sharpe"]) == 2


def test_tabella_qualifiche_confermate_e_mancanti():
    from desk.banco_classifica import classifica, markdown
    info = {"data": "2025-01-01", "origine": "finta", "mercati": {}}
    celle = []
    for nome in ("rimane", "perde", "incerta"):
        for titolo in "ABC":
            dati = {"annuo": .08, "annuo_pari_esposizione": .01, "annuo_costi_doppi": .05,
                    "prove_sharpe": [0.2], "stat": {"n": 1000, "sharpe": 2., "asimmetria": 0., "curtosi": 3.},
                    "monte_carlo": {"trade": 12, "drawdown_p05": -.2}, "finestre": [{"rendimento_oos": .04}]}
            extra = dict(dati, stat={**dati["stat"], "sharpe": -1. if nome=="perde" else 1.9})
            celle.append({"strategia": nome, "mercato": titolo, "barre": "giorno", **dati,
                          "tbill": None if nome == "incerta" else extra})
    r = classifica(info, celle)
    assert r["tbill"]["solide"] == 3
    assert r["tbill"]["confermate"] == 1
    assert r["tbill"]["non_verificabili"] == 1
    assert r["tbill"]["senza_storia"] == 3
    assert "| Regola | DSR zero | DSR DTB3 |" in markdown(r)
