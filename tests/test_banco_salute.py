"""Rotazioni B-051, solo chiusure artificiali."""

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import banco, banco_dati as dati, banco_prova, banco_salute as salute


def _prezzi():
    rng = np.random.default_rng(42)
    indice = pd.bdate_range("2014-01-02", periods=1900)
    return {t: pd.Series(np.exp(rng.normal(.0003, .01, len(indice)).cumsum()), indice)
            for t in ("XBI", "IBB", "EXV4.DE", "XPH", "EURUSD=X")}


def test_due_coppie_scelte_prima_della_chiusura_e_tasso_in_euro(monkeypatch):
    prezzi = _prezzi()
    cambio = prezzi["EURUSD=X"].iloc[1:]
    prezzi["EURUSD=X"] = cambio
    dtb3 = pd.Series(3., cambio.index)
    motore = banco_prova.prova
    chiamate = []

    def osserva(caso, *, dtb3, cambio):
        chiamate.append(list(caso.prezzi))
        indice = caso.prezzi.index
        assert cambio.index.equals(indice)
        assert set(dtb3) == {3.}
        for t in caso.prezzi:
            rif = prezzi[t].loc[indice]
            if t != "EXV4.DE":
                rif = rif / cambio
            np.testing.assert_allclose(caso.prezzi[t], rif)
        # Al primo ribilanciamento si usa la chiusura del 59, si opera
        # al 60 e si incassa solo la variazione fra 60 e 61.
        p = caso.parametri[0]
        pesi = caso.obiettivi(p)
        assert pesi.iloc[:61].isna().all().all()
        vincitore = (caso.prezzi.iloc[59] / caso.prezzi.iloc[0]).idxmax()
        assert pesi.iloc[61][vincitore] == 1
        assert pesi.iloc[61:82][vincitore].eq(1).all()
        e = motore(caso)
        e["tbill"] = {**e, "annuo_tasso": 2., "annuo_eccesso": -1.}
        return e

    monkeypatch.setattr(banco_prova, "prova", osserva)
    risultati = salute.calcola(prezzi, dtb3)
    assert chiamate == [["XBI", "IBB"], ["EXV4.DE", "XPH"]]
    for x in risultati:
        assert x["esito"] == "da scartare"
        assert "T-bill" in " ".join(x["motivi"])
        assert x["monte_carlo"]["giri"] == 1000
        assert x["prove_dsr"] == x["tbill"]["prove_dsr"] == 4
        assert 0 <= x["dsr"] <= 1
        assert x["annuo"] > x["annuo_costi_doppi"]
    json.dumps(risultati, allow_nan=False)


def test_se_manca_il_tasso_o_un_etf_la_regola_non_viene_promossa():
    p = _prezzi()
    del p["IBB"]
    risultati = salute.calcola(p, None)
    a, b = risultati
    assert a["esito"] == "inconclusiva" and "IBB" in a["motivi"][0]
    assert b["tbill"] is None and b["prove_dsr"] == 2
    assert "DTB3" in " ".join(b["motivi"])
    assert "n.d." in salute.markdown(risultati)


def test_dal_caricamento_al_report_senza_alterare_la_matrice(tmp_path, monkeypatch):
    prezzi = _prezzi()
    oggi = date(2022, 1, 1)
    fonte, parti, uscita = [tmp_path / x for x in ("input", "parti", "report")]
    origini = dict.fromkeys(banco.FREQUENZE, {})

    def storico(dest, cache, oggi, **kwargs):
        for barre in banco.FREQUENZE:
            dati.scrivi_csv(dest / f"{barre}.csv.gz", prezzi["EURUSD=X"].to_frame("EURUSD=X"))
        manifest = {"data": str(oggi), "origine": "finta", "mercati": {"EURUSD=X": origini}}
        banco._scrivi(dest / "manifest.json", manifest)
        return manifest

    def ausiliari(dest, *args, **kwargs):
        dati.scrivi_csv(dest / "segnali.csv", pd.DataFrame(index=pd.DatetimeIndex([])))
        return {}

    def yahoo(ticker, barre, oggi, cache):
        assert ticker != "EURUSD=X" and barre == "giorno"
        return prezzi[ticker].to_frame("Close")

    monkeypatch.setattr(dati, "prepara", storico)
    monkeypatch.setattr(banco.segnali, "prepara", ausiliari)
    monkeypatch.setattr(dati, "_yahoo", yahoo)
    monkeypatch.setattr(banco, "REGOLE", ("sopra_media",))
    banco.prepara(fonte, tmp_path, oggi)
    for barre in banco.FREQUENZE:
        banco.lotto(fonte, parti, barre)
    banco.raccogli(parti, uscita)
    r = json.loads((uscita / f"{oggi}.json").read_text())
    md = (uscita / f"{oggi}.md").read_text()
    assert len(r["celle"]) == 3 and len(r["salute"]) == 2
    for x in r["salute"]:
        assert x["esito"] in md and x["finestre"][0]["dal"] in md
    assert "XBI/IBB" in md and "EXV4.DE/XPH" in md and "T-bill" in md

    monkeypatch.setattr(dati, "_yahoo", lambda *args: pytest.fail("rete"))
    banco.prepara(fonte, tmp_path, oggi, offline=True)
    m = json.loads((fonte / "manifest.json").read_text())
    assert all(x["esito"] == "inconclusiva" for x in m["salute"])


def test_serve_un_vantaggio_sul_passivo_e_una_maggioranza_di_finestre_positive():
    t = dict(annuo=.08, annuo_tasso=.03, annuo_pari_esposizione=.05, annuo_costi_doppi=.04, dsr=.97,
             monte_carlo={"trade": 14, "drawdown_p05": -.23},
             finestre=[{"rendimento_oos": .05}, {"rendimento_oos": .04}])
    assert salute._verdetto({"tbill": t})[0] == "da verificare"
    t["annuo_pari_esposizione"] = .09
    assert salute._verdetto({"tbill": t})[0] == "da scartare"
    t["annuo_pari_esposizione"] = .05
    t["finestre"][0]["rendimento_oos"] = -.01
    assert salute._verdetto({"tbill": t})[0] == "da scartare"
