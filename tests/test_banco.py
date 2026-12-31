"""Prove sintetiche dal segnale al report. Nessuna fonte di rete."""

import json
from datetime import date
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
import yaml

from desk import backtest as bt
from desk import banco, banco_classifica as graduatoria, banco_dati as dati
from desk import banco_prova as motore
from desk import banco_strategie as strategie
from desk import combinata as cb
from desk import portafogli as pf


def _prezzi(indice, seme=2):
    rng = np.random.default_rng(seme)
    return pd.Series(100 * np.exp(rng.normal(0.0004, 0.013, len(indice)).cumsum()), index=indice)


def _orari(sedute=400):
    return pd.DatetimeIndex([d + pd.Timedelta(hours=h, minutes=30)
                             for d in pd.bdate_range("2024-01-02", periods=sedute) for h in range(9, 16)])


def test_finestre_mobili_escludono_futuro_e_storia_scaduta(monkeypatch):
    monkeypatch.setitem(motore.FINESTRE, "giorno", (252, 4, 2))
    t = pd.bdate_range("2025-01-02", periods=10)
    r = pd.DataFrame({0: [10, 11, 1, 2, -3, -4, 9, 10, 1, 2],
                      1: [-10, -11, -1, -2, 3, 4, -9, -10, -1, -2]}, index=t)
    blocchi = motore.finestre(r, "giorno")
    assert [b["variante"] for b in blocchi] == [0, 1, 0]
    assert all(x["al_is"] < x["dal"] for x in blocchi)
    assert blocchi[1]["dal_is"] == str(t[2].date())
    r.iloc[6:] = 0
    assert motore.finestre(r, "giorno")[:2] == blocchi[:2]
    with pytest.raises(ValueError, match="due finestre"):
        motore.finestre(r.iloc[:7], "giorno")


def test_selezione_oraria_non_taglia_una_seduta(monkeypatch):
    monkeypatch.setitem(motore.FINESTRE, "ora", (252, 10, 5))
    r = _prezzi(_orari(21)).pct_change().dropna()
    blocchi = motore.finestre(r.to_frame(), "ora")
    assert len(blocchi) == 2
    giorni = r.index.normalize().unique()
    assert blocchi[0]["dal"] == str(giorni[11].date())
    assert blocchi[0]["al"] == str(giorni[15].date())


def test_ogni_regola_del_motore_gira_almeno_su_un_mercato():
    assert set(banco.REGOLE) == (set(bt.REGOLE) | set(pf.REGOLE_MULTI) | {"mix_" + x for x in cb.REGOLE}) - strategie.SOLO_SCHEDE
    assert strategie.SOLO_SCHEDE == {"momento_ampiezza", "pressione_copertura", "quota_short_settori", "stagionalita", "momento_curva", "pendenza_curva"}  # ogni esclusione dal banco è dichiarata qui
    giorni = pd.bdate_range("2017-01-02", periods=1580)
    rng = np.random.default_rng(92)
    prezzi = {x: _prezzi(giorni, i) for i, x in enumerate([
        "AAPL", "SP500_TR", "UST_7_10Y", "^GSPC", *strategie.TASSI])}
    prezzi.update({
        "^VIX": pd.Series(rng.uniform(14, 25, len(giorni)), index=giorni),
        "^VIX3M": pd.Series(20., index=giorni),
        "insider:AAPL": pd.Series(np.where(np.arange(len(giorni)) % 70, 0., 3.), index=giorni),
        "sue:AAPL": pd.Series(rng.normal(size=len(giorni)), index=giorni),
        "riunioni:FOMC": pd.Series((np.arange(len(giorni)) % 32 == 0).astype(float), index=giorni),
    })
    for coppia in strategie.TASSI.values():
        for tasso in coppia:
            prezzi[tasso] = pd.Series(rng.uniform(1, 4, len(giorni)), index=giorni)
    ore = {"AAPL": _prezzi(_orari())}
    aperture = {"AAPL": ore["AAPL"] * 0.999}
    for regola in banco.REGOLE:
        mercato = "EURUSD=X" if regola == "carry" else "AAPL"
        oraria = regola in {"gap_ritorno", "overnight"}
        caso = strategie.configura(regola, mercato, "ora" if oraria else "giorno",
                                   ore if oraria else prezzi, aperture)
        esito = motore.prova(caso)
        json.dumps(esito, allow_nan=False)
        assert esito["annuo_costi_doppi"] <= esito["annuo"] + 1e-12
        assert esito["stat"]["n"] == len(esito["finestre"]) * (63 if oraria else 252)
        mc = esito["monte_carlo"]
        assert mc["giri"] == (1000 if mc["trade"] >= 2 else 0)
        if regola == "overnight":
            assert mc["trade"] == esito["stat"]["n"]
        if regola == "carry":
            assert not caso.riferimento().equals(caso.prezzi[mercato].pct_change())


def test_passivo_stesso_paniere_esclude_il_segnale():
    indice = pd.bdate_range("2023-01-02", periods=3)
    prezzi = {k: pd.Series(v, index=indice) for k, v in
              {"A": [1., 1., 1.], "UST_7_10Y": [100, 110, 110], "^VIX": [20, 70, 90]}.items()}
    caso = strategie.configura("scambio_livello", "A", "giorno", prezzi, {})
    assert caso.negoziabili() == ["A", "UST_7_10Y"]
    assert caso.riferimento().dropna().to_list() == pytest.approx([.05, 0])


def test_mancanza_di_una_barra_in_una_variante_non_cancella_la_perdita(monkeypatch):
    c = _prezzi(pd.bdate_range("2014-01-01", periods=1600))
    caso = strategie.configura("sopra_media", "A", "giorno", {"A": c}, {})
    obiettivi = caso.obiettivi

    def con_buco(p):
        pesi = obiettivi(p)
        if p == caso.parametri[1]:
            pesi.iloc[-100] = np.nan
        return pesi

    monkeypatch.setattr(caso, "obiettivi", con_buco)
    with pytest.raises(ValueError, match="serie interrotta"):
        motore.prova(caso)


def test_orari_degeneri_e_overnight_senza_ingressi():
    c = _prezzi(pd.bdate_range("2023-01-02", periods=400))
    with pytest.raises(ValueError, match="multipli"):
        strategie.configura("sopra_media", "A", "ora", {"A": c}, {})
    ore = _orari()
    prezzi = {"A": _prezzi(ore[ore.hour < 15])}
    with pytest.raises(ValueError, match="15:30"):
        strategie.configura("overnight", "A", "ora", prezzi, prezzi)


def test_costi_doppi_non_riaddestrano_e_includono_i_cambi_di_blocco(monkeypatch):
    indice = pd.bdate_range("2025-01-01", periods=10)
    c = pd.Series(100., index=indice).to_frame("A")
    caso = strategie.Caso("sopra_media", "A", "giorno", c, [{"peso": 1.}, {"peso": 0.}])
    monkeypatch.setattr(caso, "obiettivi", lambda p: pd.DataFrame({"A": p["peso"]}, index=indice[1:]))
    chiamate = []

    def decidi(r, barre):
        chiamate.append(barre)
        return [{"dal": str(indice[i].date()), "al": str(indice[i + 1].date()), "variante": k}
                for i, k in [(4, 0), (6, 1), (8, 0)]]

    monkeypatch.setattr(motore, "finestre", decidi)
    e = motore.prova(caso)
    assert chiamate == ["giorno"]
    assert e["annuo"] == pytest.approx((1 - .001)**(3 * 252/6) - 1)
    assert e["annuo_costi_doppi"] == pytest.approx((1 - .002)**(3 * 252/6) - 1)
    assert e["esposizione"] == pytest.approx(2/3)
    assert e["annuo_pari_esposizione"] == 0


def test_settimane_annualizzate_e_confronto_sulle_stesse_barre():
    c = _prezzi(pd.date_range("2015-01-02", periods=450, freq="W-FRI"))
    caso = strategie.configura("sopra_media", "A", "settimana", {"A": c}, {})
    e = motore.prova(caso)
    riferimento = c.pct_change().loc[e["finestre"][0]["dal"]:] * e["esposizione"]
    assert 0 < e["esposizione"] < 1
    assert e["stat"]["n"] == len(riferimento)
    assert e["annuo_pari_esposizione"] == pytest.approx((1 + riferimento).prod()**(52/len(riferimento)) - 1)
    assert e["sharpe_pari_esposizione"] == pytest.approx(riferimento.mean()/riferimento.std()*np.sqrt(52))


def test_da_archivio_a_report_e_rifiuto_lotti_incompleti(tmp_path, monkeypatch):
    monkeypatch.setattr(dati, "_YAHOO", {"SP500_TR": "SPY"})
    monkeypatch.setattr(dati, "_EXTRA", ())
    monkeypatch.setattr(banco, "REGOLE", ("sopra_media", "gap_ritorno", "rsi_ritorno"))
    file = tmp_path / "csv.zip"
    chiusure = _prezzi(pd.bdate_range("2015-01-02", periods=2200))
    with ZipFile(file, "w") as z:
        z.writestr("catalogo.csv", "N.,id,Voce di Vincenzo / nome,Tipo,Fonte,Codice,Frequenza,Valuta,Rendimento\n"
                   "F23,SP500_TR,Indice,E,yahoo,^SP500TR,D,USD,TR\n")
        z.writestr("vintage/SP500_TR.csv", "periodo,valore,noto_dal,qualita,fonte\n" + "".join(
            f"{d.date()},{v},{d.date()},mercato,yahoo\n" for d, v in chiusure.items()))
    sorgente, parti, uscita = [tmp_path / x for x in ("input", "parti", "data/banco")]
    oggi = date(2026, 12, 16)
    banco.prepara(sorgente, tmp_path / "cache", oggi, file, offline=True)
    for barre in banco.FREQUENZE:
        banco.lotto(sorgente, parti, barre)
    banco.raccogli(parti, uscita)
    r = json.loads((uscita / f"{oggi}.json").read_text())
    assert len(r["celle"]) == 9
    assert r["prove_dsr"] == 8
    for x in r["celle"]:
        if x["barre"] == "ora" or x["strategia"] == "gap_ritorno":
            assert "motivo" in x
        else:
            assert 0 <= x["dsr"] <= 1
    assert "4 prove su 9" in (uscita / f"{oggi}.md").read_text()
    lotto = parti / "giorno.json"
    pezzo = json.loads(lotto.read_text())
    pezzo["celle"].pop()
    lotto.write_text(json.dumps(pezzo))
    with pytest.raises(ValueError, match="mancanti"):
        banco.raccogli(parti, uscita)
    pezzo["dati"]["impronta"] = "altro campione"
    lotto.write_text(json.dumps(pezzo))
    with pytest.raises(ValueError, match="esecuzioni diverse"):
        banco.raccogli(parti, uscita)


def test_top_cinque_per_strategia_e_distinzione_fra_scarti_e_mancanti():
    celle = []
    for i in range(7):
        for m in "ABC":
            celle.append({"strategia": f"s{i}", "mercato": m, "barre": "giorno",
                          "annuo": .03 + i / 100, "annuo_costi_doppi": .01 if i else -.1,
                          "annuo_pari_esposizione": .02, "prove_sharpe": [0.1],
                          "stat": {"n": 1000, "sharpe": 2., "asimmetria": 0., "curtosi": 3.},
                          "finestre": [{"rendimento_oos": .04}],
                          "monte_carlo": {"trade": 12, "drawdown_p05": -.2}})
    celle.append({"strategia": "senza", "motivo": "storico assente"})
    r = graduatoria.classifica({"data": "2026-12-16"}, celle)
    assert r["prime_cinque"] == ["s6", "s5", "s4", "s3", "s2"]
    assert r["classifica"][-1]["esito"] == "inconclusiva"
    assert r["classifica"][-2]["esito"] == "da scartare"
    assert "costi doppi" in r["classifica"][-2]["motivi"][0]


def test_scegliere_la_regola_migliore_del_passato():
    # Sei regole, sei anni: una vince sempre, quindi la scelta sul passato regge. Una settima ha altre date ed esce.
    def cella(nome, rendimenti, inizio=2015):
        return {"strategia": nome, "mercato": "A", "barre": "giorno", "stat": {},
                "finestre": [{"dal": f"{inizio + i}-01-02"} for i in range(len(rendimenti))],
                "tbill": {"finestre": [{"rendimento_oos": r} for r in rendimenti]}}
    celle = [cella(f"s{k}", [k / 100 + (-1) ** (i + k) / 1000 for i in range(6)]) for k in range(6)]
    celle += [cella("altra", [9.0] * 6, inizio=1990), {"strategia": "x", "mercato": "A", "barre": "giorno", "motivo": "n"}]
    s = graduatoria._scelta_sul_passato(celle)
    assert s["mercati"] == 1 and s["pbo_mediana"] == 0 and s["per_mercato"]["A"]["regole"] == 6
    assert graduatoria._scelta_sul_passato(celle[-1:]) is None


def test_workflow_in_sincrono_con_la_matrice():
    workflow = Path(__file__).parents[1] / ".github/workflows/banco.yml"
    cfg = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in cfg["on"]
    orari = cfg["on"].get("schedule")  # dal 20/12 il sabato gira nel repo pubblico desk-calcolo; qui solo a mano
    assert orari is None or orari[0]["cron"].endswith(" 6")
    jobs = cfg["jobs"]
    assert set(jobs["prova"]["strategy"]["matrix"]["barre"]) == set(banco.FREQUENZE)
    assert cfg["permissions"]["contents"] == "read"
    assert jobs["classifica"]["permissions"]["contents"] == "write"
    assert "MDA_TOKEN" not in str(jobs["prova"]) + str(jobs["classifica"])
    assert "actions/cache@" in str(jobs["prepara"])
    assert sum(int(x["timeout-minutes"]) * (3 if k == "prova" else 1) for k, x in jobs.items()) <= 32
