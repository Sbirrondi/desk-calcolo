import numpy as np
import pandas as pd
import pytest

from desk import aumenti_capitale as ac

D = pd.bdate_range("2010-01-04", periods=900)


def _caso(**k):
    return {"nome": "X", "simbolo_yahoo": "X", "paese": "Italia", "data_intenzione": None, "data_termini": None,
            "primo_giorno_senza_diritti": str(D[400].date()), "fine_sottoscrizione": str(D[410].date()),
            "certezza_date": "letta", "stato_oggi": "quotata", "escluso": None, **k}


def _serie(crollo=0.5, dopo=1.2, n=900):
    v = np.full(900, 100.0)
    v[300:] = 100 * (1 - crollo)
    v[401:] = 100 * (1 - crollo) * dopo
    return pd.Series(v, D)[:n]


INDICE = pd.Series(np.full(900, 50.0), D)


def test_ingresso_a_crisi_e_costi():
    a = ac.analizza([_caso()], {"X": _serie()}, INDICE)
    r = a["A"][252][0]
    assert r["crisi"] and r["entrata"] == str(D[400].date()) and r["uscita"] == str(D[652].date())
    assert r["rendimento"] == pytest.approx(0.2 - ac.COSTO) and r["eccesso"] == pytest.approx(0.2 - ac.COSTO)
    b = a["B"][63][0]                                   # il giorno dopo la fine della sottoscrizione: salto già passato
    assert b["entrata"] == str(D[411].date()) and b["rendimento"] == pytest.approx(-ac.COSTO)


def test_non_in_crisi_sotto_il_40_per_cento():
    a = ac.analizza([_caso()], {"X": _serie(crollo=0.39)}, INDICE)
    assert a["A"][252][0]["crisi"] is False


def test_la_crisi_guarda_solo_prima_dei_termini():
    s = _serie(crollo=0.0)
    s.iloc[398:400] = 40.0                              # crollo dopo la pubblicazione dei termini
    a = ac.analizza([_caso(data_termini=str(D[397].date()))], {"X": s}, INDICE)
    assert a["A"][252][0]["crisi"] is False


def test_variante_c_esce_con_i_diritti_dentro():
    a = ac.analizza([_caso(data_intenzione=str(D[350].date()))], {"X": _serie()}, INDICE)
    c = a["C"][0]
    assert c["entrata"] == str(D[351].date()) and c["uscita"] == str(D[399].date())


def test_sparite_fallite_e_non_maturate():
    corta = {"X": _serie(n=500)}
    r = ac.analizza([_caso(stato_oggi="fallita")], corta, INDICE)["A"][252][0]
    assert r["sparita"] and r["rendimento"] == -1.0
    r = ac.analizza([_caso(stato_oggi="comprata")], corta, INDICE)["A"][252][0]
    assert r["rendimento"] == pytest.approx(0.2 - ac.COSTO)
    assert ac.analizza([_caso()], corta, INDICE[:500])["A"][252] == []     # l'anno non è ancora passato


def test_senza_prezzi_e_conti():
    a = ac.analizza([_caso(simbolo_yahoo=None), _caso(simbolo_yahoo="Y")], {"Y": _serie()[395:]}, INDICE)
    assert len(a["senza_prezzi"]) == 2                  # nessun simbolo; storia troppo corta
    c = ac.conti_spariti([{"eccesso": 0.3, "indice": 0.0}] * 2, [_caso(), _caso(stato_oggi="fallita")], [])
    assert c["solo_con_prezzi"] == 0.3 and c["fallite_a_zero"] == pytest.approx((0.6 - 1 - ac.COSTO) / 4, abs=1e-4)
    assert c["tutte_a_zero"] == pytest.approx((0.6 - 2) / 4)


def test_verdetto():
    s = {"casi": 40, "eccesso_medio": 0.1, "t_per_trimestre": 3.2, "dopo_tasse": 0.1, "indice_medio": 0.05,
         "eccesso_senza_3_migliori": 0.02}
    c = {"solo_con_prezzi": 0.1, "fallite_a_zero": 0.05}
    assert ac.verdetto(s, c, 0.1) == "passa"
    assert ac.verdetto({**s, "t_per_trimestre": 2.0}, c, 0.1) == "bocciata"
    assert ac.verdetto({**s, "casi": 20}, c, 0.1).startswith("non decidibile")
    assert ac.verdetto(s, c, 0.3).startswith("non decidibile")
    assert ac.verdetto(s, {**c, "fallite_a_zero": -0.01}, 0.1).startswith("non decidibile")


def test_risultato_completo_ed_esclusi():
    e = [_caso(), _caso(simbolo_yahoo="Z"), _caso(escluso="fondo"), _caso(primo_giorno_senza_diritti=None, stato_oggi="azzerata"),
         _caso(primo_giorno_senza_diritti=None)]
    r = ac.risultato(e, {"X": _serie()}, INDICE)
    assert (r["casi_con_data"], r["fallite_senza_data"], r["altre_senza_data"]) == (2, 1, 1)
    assert r["quota_mancanti"] == pytest.approx(2 / 3, abs=1e-3) and r["verdetto"].startswith("non decidibile")


def test_elenco_vero_in_ordine():
    for r in ac.carica():
        g = r["primo_giorno_senza_diritti"]
        if g:
            assert "2009-01-01" <= g <= "2025-12-19", r["nome"]
            assert not r["data_termini"] or r["data_termini"] <= g, r["nome"]
            assert not r["data_intenzione"] or r["data_intenzione"] <= g, r["nome"]
            assert not r["fine_sottoscrizione"] or r["fine_sottoscrizione"] >= g, r["nome"]


def test_diagnosi_attorno_allo_stacco():
    d = ac.diagnosi([_caso()], {"X": _serie()}, INDICE)[0]
    assert d["variazioni"] == [0, 0, 0, pytest.approx(0.2), 0, 0]
    assert d["sottoscrizione"] == pytest.approx(0.2) and d["sottoscrizione_dal_giorno_dopo"] == 0
