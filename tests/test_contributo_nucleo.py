"""Regola del nucleo (CEO 22/12): una strategia nuova si promuove solo se aggiunge al nucleo dopo le tasse."""


import numpy as np
import pandas as pd

from desk import contributo_nucleo as cn

R = dict(cn.PREDEFINITA)


def _nucleo(tmp_path, anni=8):
    d = pd.bdate_range("2010-01-01", periods=252 * anni)
    rng = np.random.default_rng(1)
    s = 100 * np.cumprod(1 + 0.0004 + 0.01 * rng.standard_normal(len(d)))
    s[len(d) // 2: len(d) // 2 + 60] *= np.linspace(1, 0.6, 60)  # un crollo
    s[len(d) // 2 + 60:] *= 0.6
    i = 100 * np.cumprod(1 + 0.0001 + 0.003 * rng.standard_normal(len(d)))
    f = tmp_path / "backtest" / "nucleo_giornaliero.csv"
    f.parent.mkdir(parents=True)
    pd.DataFrame({"data": d.strftime("%Y-%m-%d"), "s": s, "i": i, "fx": 1.0}).to_csv(f, index=False)
    return f


def _esito(curva, dal="2010-01-08"):
    w = pd.date_range(dal, periods=len(curva), freq="W-FRI")
    return {"ticker": "XYZ", "verdetto": "PROMOSSA", "motivo": "supera tutte le soglie", "direzione": "long",
            "fuori_campione": {}, "curva_fuori_campione": {"date": [str(x.date()) for x in w],
                                                            "strategia": list(curva)}}


def test_una_strategia_che_rende_molto_aggiunge(tmp_path):
    n = cn.nucleo_settimanale(_nucleo(tmp_path))
    e = _esito(np.cumprod(np.full(len(n), 1.004)))
    c = cn.misura(e, n, R)
    assert c["esito"] == "aggiunge" and c["al"] <= n.attrs["ultimo"]  # la settimana in corso non porta date future


def test_la_liquidita_non_aggiunge_perche_i_treasury_fanno_meglio(tmp_path):
    n = cn.nucleo_settimanale(_nucleo(tmp_path))
    c = cn.misura(_esito(np.ones(len(n))), n, R)
    assert c["esito"] == "non aggiunge" and c["con_strategia"]["dd_pct"] > c["nucleo"]["dd_pct"]


def test_scheda_nuova_promossa_che_non_aggiunge_diventa_da_rivedere(tmp_path):
    _nucleo(tmp_path)
    n = cn.nucleo_settimanale(tmp_path / "backtest" / "nucleo_giornaliero.csv")
    e = _esito(np.ones(len(n)))
    nuova = cn.applica(e, tmp_path / "2026-12-23-x.md", tmp_path, tmp_path)
    vecchia = cn.applica(e, tmp_path / "2026-12-13-x.md", tmp_path, tmp_path)
    assert nuova["verdetto"] == "DA RIVEDERE" and "nucleo" in nuova["motivo"]
    assert vecchia["verdetto"] == "PROMOSSA" and vecchia["contributo_nucleo"]["vincolante"] is False
    assert "Contributo al nucleo" in cn.riga(nuova["contributo_nucleo"])


def test_senza_dati_del_nucleo_una_nuova_non_si_promuove(tmp_path):
    e = cn.applica(_esito([1.0, 1.1]), tmp_path / "2026-12-30-x.md", tmp_path, tmp_path)
    assert e["verdetto"] == "DA RIVEDERE" and e["contributo_nucleo"]["esito"] == "n.d."


def test_tasse_annuali_della_strategia_e_perdite_perse():
    w = pd.date_range("2015-01-02", periods=157, freq="W-FRI")
    g = pd.DataFrame({"azioni": 1.0, "treasury": 1.0, "strategia": np.linspace(1, 2, len(w))}, index=w)
    lordo = cn.simula(g, {"strategia": 1.0}, {"strategia": 0.0}, {"strategia"})
    netto = cn.simula(g, {"strategia": 1.0}, {"strategia": 0.26}, {"strategia"})
    assert netto["resa_dopo_tasse_pct"] < lordo["resa_dopo_tasse_pct"]
    piatto = cn.simula(g.assign(strategia=1.0), {"strategia": 1.0}, {"strategia": 0.26}, {"strategia"})
    assert abs(piatto["resa_dopo_tasse_pct"]) < 1e-9


def test_valuta_dai_simboli():
    assert cn.in_euro({"universo": ["SPYL.DE", "VEGF.DE"]}) and not cn.in_euro({"ticker": "SPY"})
    assert cn.in_euro({"universo": ["EXV1.DE", "^VIX"]})


def test_etichetta_e_scrittura_negli_esiti(tmp_path):
    n = cn.nucleo_settimanale(_nucleo(tmp_path))
    e = _esito(np.ones(len(n)))
    (tmp_path / "backtest" / "2026-12-13-x.json").write_text(__import__("json").dumps(e), encoding="utf-8")
    assert cn.scrivi(tmp_path / "backtest", tmp_path, tmp_path) == 1
    salvato = __import__("json").loads((tmp_path / "backtest" / "2026-12-13-x.json").read_text())
    assert salvato["verdetto"] == "PROMOSSA" and salvato["contributo_nucleo"]["vincolante"] is False
    assert cn.etichetta_di(tmp_path, "2026-12-13-x") == cn.ETICHETTA
    assert cn.etichetta_di(tmp_path, "manca") is None


def test_il_campionato_mostra_l_etichetta():
    from desk import paper

    riga = {"nome": "x", "lega": "promosse", "stato": "attiva", "rendimento": 0.01, "non_aggiunge_nucleo": cn.ETICHETTA}
    t = paper.testo({"data": "2026-12-22", "strategie": [riga], "leghe": paper.LEGHE})
    assert cn.ETICHETTA.capitalize() in t and "non si propone per il conto vero" in t


def test_nel_campionato_l_etichetta_e_un_segno_con_una_legenda_sola():
    from desk import paper

    righe = [{"nome": n, "lega": "promosse", "stato": "attiva", "rendimento": 0.01, "non_aggiunge_nucleo": cn.ETICHETTA}
             for n in ("a", "b", "c")]
    t = paper.testo({"data": "2026-12-22", "strategie": righe, "leghe": paper.LEGHE})
    assert t.count(cn.ETICHETTA.capitalize()) == 1 and cn.ETICHETTA not in t.replace(cn.ETICHETTA.capitalize(), "")
    assert "| a † |" in t and "| c † |" in t
