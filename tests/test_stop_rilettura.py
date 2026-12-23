"""Stop sulla chiusura, rilettura contro il settore, asticella e raccomandazione, con dati finti."""
import numpy as np
import pandas as pd
import pytest

from desk import stop_rilettura as sr


def test_stop_scatta_sulla_chiusura_e_vende_all_apertura_dopo():
    c, o = np.array([.9, .81, .7, 1.2]), np.array([.95, .5, .75, .8])
    assert sr.uscita(o, c, np.ones(4), -.18, False) == 2        # chiude a 0,81, sotto 0,82: si vende il giorno dopo
    assert sr.uscita(o, np.array([.9, .85, .9]), np.ones(3), -.18, False) is None
    assert sr.uscita(o, np.array([.9, .7]), np.ones(2), -.18, False) is None   # ultimo giorno: esce comunque a scadenza


def test_rilettura_tiene_se_cade_il_settore_e_ricontrolla():
    c = np.full(60, .8)
    assert sr.uscita(c, c, np.full(60, .85), -.18, True) is None
    s = np.where(np.arange(60) < 21, .85, 1.0)                  # al secondo controllo il settore è risalito
    assert sr.uscita(c, c, s, -.18, True) == 22
    assert sr.uscita(c, c, np.ones(60), -.18, True) == 1


def test_valori_netti():
    assert sr.valore(1.1) == pytest.approx((.1 - .0015 - .00165) * .74)
    assert sr.con_indice(.8, 1.0) == pytest.approx(sr.valore(.8) - .8 * .003 * .74)


def test_asticella():
    d = pd.DataFrame({"s_uscita": [True, True, False], **{f"s_{c}": [-.2, -.2, .5] for c in ("fermi", "indice")},
                      **{f"nessuno_{c}": [.2, -.4, .5] for c in ("fermi", "indice")}})
    a = sr.asticella(d, "s")["fermi"]
    # scelte perfette: media 0; sempre sbagliate: -0,3; vendere sempre -0,2; tenere sempre -0,1
    assert a == {"tenere_era_giusto": .5, "pareggia_lo_stop": pytest.approx(1 / 3), "pareggia_nessuno_stop": pytest.approx(2 / 3)}


def test_esito_e_raccomandazione():
    def c(t):
        return {k: {"t": t, "periodi": {p: t for p in sr.PERIODI}} for k in ("fermi", "indice")}
    assert [sr.segno(c(t)) for t in (3, -3, 1)] == ["meglio", "peggio", "incerto"]
    b = {"confronti": {"stop_18 contro nessuno": {"esito": "peggio"}, "rilettura_18 contro stop_18": {"esito": "meglio"}},
         "regole": {"nessuno": {"oltre_meta": .03}, "rilettura_18": {"oltre_meta": .01}}}
    assert sr.raccomandazione(b).startswith("rilettura con")
    b["regole"]["rilettura_18"]["oltre_meta"] = .025
    assert "taglia" in sr.raccomandazione(b)
    b["confronti"]["stop_18 contro nessuno"]["esito"] = "incerto"
    assert sr.raccomandazione(b) == "stop automatico"


def test_prova_intera_e_settore_giusto():
    rng = np.random.default_rng(5)
    g = pd.bdate_range("2000-01-03", periods=1100)
    n = len(g)
    s = rng.normal(0, .012, (n, 2))
    S = pd.DataFrame(100 * np.exp(np.cumsum(s, 0)), g, ["XLE", "XLK"])
    S["XLC"] = np.nan                                           # settore non ancora nato: si ignora
    C = pd.DataFrame({f"T{k}": 50 * np.exp(np.cumsum(s[:, k % 2] + rng.normal(0, .015, n))) for k in range(8)}, g)
    C.iloc[700:, 0] = np.nan
    spy = S["XLK"]
    iv = pd.DataFrame({"ticker": list(C), "company": list(C), "inizio": pd.Timestamp("1999-01-01"),
                       "fine": pd.to_datetime([None] * 8), "riusato": False})
    d = sr.operazioni(C.shift(1), C, S, spy, iv)
    r = sr.resoconto(d)["tutti"]
    assert r["operazioni"] == len(d) > 100
    assert r["regole"]["rilettura_18"]["quota_uscite"] <= r["regole"]["stop_18"]["quota_uscite"]
    tenuti = d[~d["stop_18_uscita"]]
    assert (tenuti["stop_18_indice"] == tenuti["nessuno_indice"]).all()
    assert 0 <= r["falliti"]["stop_18"] < 1
