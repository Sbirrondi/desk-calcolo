"""B-006b, barre etichettate all'inizio dell'ora come in Yahoo. Nessun dato esterno."""

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import portafogli as pf
from desk.cli import main


def _prezzi(n=503, ore=(9, 15)):
    idx = pd.DatetimeIndex([g + pd.Timedelta(hours=h, minutes=30)
                            for g in pd.bdate_range("2023-01-02", periods=n) for h in ore])
    r = np.random.default_rng(42).normal(.0002, .006, (len(idx), 2))
    return pd.DataFrame(100 * (1 + r).cumprod(axis=0), index=idx, columns=["A", "B"])


def _oraria(regola="pesi_uguali", **opzioni):
    return pf.StrategiaMulti(["A", "B"], regola, barre="ora", **opzioni)


@pytest.mark.parametrize("opzioni", [{"barre": "minuto"}, {"stop_pct": 100}, {"stop_pct": 0},
                                    {"sedute_max": 0}, {"sedute_max": 1.5}, {"sedute_max": True},
                                    {"barre": "ora", "regola": "prefestivi"},
                                    {"barre": "ora", "universo": ["A", "fred:T"]}])
def test_configurazioni_incoerenti(opzioni):
    with pytest.raises(ValueError):
        pf.StrategiaMulti(**{"universo": ["A", "B"], "regola": "pesi_uguali", **opzioni})


def test_ora_senza_riempire_buchi_e_passaggio_a_yahoo(monkeypatch):
    c = _prezzi(4)
    chiamate = []

    def finto(ticker, colonna="Close", barre="giorno"):
        chiamate.append((ticker, barre))
        return c[ticker].drop(c.index[3]) if ticker == "B" else c[ticker]

    monkeypatch.setattr(bt, "storico_yahoo", finto)
    allineati = pf.carica(_oraria(dal=date(2023, 1, 3)))
    assert chiamate == [("A", "ora"), ("B", "ora")]
    pd.testing.assert_frame_equal(allineati, c.iloc[2:].drop(c.index[3]))
    with pytest.raises(ValueError, match="orar"):
        pf.allinea({"A": pd.Series([10, 11], index=pd.bdate_range("2023-01-02", periods=2))}, barre="ora")
    with pytest.raises(ValueError, match="duplicat"):
        pf.allinea({"A": pd.concat([c.A, c.A])}, barre="ora")


def test_overnight_csv_con_fuso_e_ora_legale(tmp_path):
    c = _prezzi(100)  # include il passaggio all'ora legale americana
    for t, fuso in [("A", "UTC"), ("B", "America/New_York")]:
        idx = c.index.tz_localize("America/New_York").tz_convert(fuso)
        pd.DataFrame({"Datetime": idx, "Open": c[t] - 1, "Close": c[t]}).to_csv(tmp_path / f"{t}.csv", index=False)
    s = _oraria("overnight")
    prezzi = pf.carica(s, tmp_path)
    pd.testing.assert_frame_equal(prezzi, c, check_freq=False, check_names=False)
    pd.testing.assert_frame_equal(s.aperture, c - 1, check_freq=False, check_names=False)
    pd.DataFrame({"Date": c.index, "Close": c.A}).to_csv(tmp_path / "A.csv", index=False)
    with pytest.raises(ValueError, match="apertura"):
        pf.carica(s, tmp_path)


def test_frequenza_e_orari_incompatibili_non_danno_un_verdetto():
    c = _prezzi()
    with pytest.raises(ValueError, match="barre"):
        pf.esamina_multi(c, pf.StrategiaMulti(list(c), "pesi_uguali"))
    with pytest.raises(ValueError, match="orar"):
        pf.esamina_multi(c.iloc[::2], _oraria())
    with pytest.raises(ValueError, match="15:30"):
        pf.esamina_multi(c.set_axis(c.index - pd.Timedelta(minutes=30)), _oraria("overnight"))


@pytest.mark.parametrize("valore", [0, -1, np.inf])
def test_prezzi_orari_invalidi(valore):
    c = _prezzi(3)
    s = _oraria("overnight")
    s.aperture = c.copy()
    s.aperture.iloc[2, 0] = valore
    with pytest.raises(ValueError, match="apertura"):
        pf.rendimenti_multi(c, s, {})
    c.iloc[1, 0] = valore
    with pytest.raises(ValueError, match="prezzi"):
        pf.rendimenti_multi(c, _oraria(), {})


def test_stop_sulla_chiusura_per_gamba_con_costi_e_senza_rientro():
    c = _prezzi(3)
    c["A"], c["B"] = [100, 90, 120, 110, 110, 110], 100
    r, lordo, pos = pf.rendimenti_multi(c, _oraria(stop_pct=10, costi_bps=10), {})
    assert pos.A.tolist() == [.5, 0, 0, 0, 0]
    assert pos.B.eq(.5).all() and lordo.tolist() == [1, .5, .5, .5, .5]
    assert r.to_numpy() == pytest.approx([-.051, -.0005, 0, 0, 0])


def test_stop_corto_con_ribilanciamento_inversione_e_uscita_a_tempo(monkeypatch):
    c = _prezzi(4)
    c["A"], c["B"] = [100, 104, 106, 102, 102, 103, 103, 103], 100

    def regola(c):
        return pd.DataFrame({"A": [-.5, -.4, -.4, -.4, .5, .5, .5, .5], "B": 0}, index=c.index)

    monkeypatch.setitem(pf.REGOLE_MULTI, "finta", regola)
    s = _oraria("finta", stop_pct=5, sedute_max=3, direzione="long_short", costi_bps=0)
    _, _, pos = pf.rendimenti_multi(c, s, {})
    assert pos.A.tolist() == [-.5, -.4, 0, 0, .5, .5, .5]
    s.sedute_max = 2
    assert pf.rendimenti_multi(c, s, {})[2].A.tolist() == [-.5, -.4, 0, 0, .5, .5, 0]


def test_vol_obiettivo_usa_solo_sedute_gia_chiuse_e_rispetta_la_leva():
    c = _prezzi(90)
    s = _oraria(vol_obiettivo=.05, leva_max=.8)
    _, lordo, _ = pf.rendimenti_multi(c, s, {})
    assert lordo.index[0] == c.index[80]  # 40 sedute minime
    assert lordo.max() <= .8 + 1e-10
    assert lordo.groupby(lordo.index.normalize()).nunique().eq(1).all()
    c.iloc[-2] *= 1.5
    pd.testing.assert_series_equal(lordo, pf.rendimenti_multi(c, s, {})[1])


def test_storia_in_sedute_e_confronto_dalla_prima_barra_fuori_campione(monkeypatch):
    s = _oraria(costi_bps=0)
    assert pf.esamina_multi(_prezzi(200, (9, 10, 11, 12, 13)), s)["verdetto"] == "DATI INSUFFICIENTI"
    c = _prezzi()
    c.iloc[200:] *= 1.2  # salto ancora in campione, prima barra di prova alla riga 201
    monkeypatch.setattr(bt, "giudica", lambda *args: ("PROMOSSA", "supera le soglie"))
    e = pf.esamina_multi(c, s)
    assert e["barre"] == "ora" and e["verdetto"] == "DA RIVEDERE"
    assert e["anni_di_storia"] == 2
    o, b = e["fuori_campione"], e["compra_e_tieni_stesso_periodo"]
    atteso = bt.giornaliero(c.pct_change().mean(axis=1).iloc[201:])
    assert o["giorni"] == b["giorni"] == e["per_regime"]["non_classificati"] == len(atteso)
    assert o["sharpe"] == pytest.approx(bt.sharpe(atteso))
    assert b["sharpe"] == pytest.approx(o["sharpe"])
    assert e["curva_fuori_campione"]["strategia"] == e["curva_fuori_campione"]["confronto"]
    assert e["combinazioni"][0]["sharpe"] == pytest.approx(bt.sharpe(bt.giornaliero(c.pct_change().mean(axis=1).iloc[1:])))
    assert e["scelte_walk_forward"][0]["sharpe_blocco"] == pytest.approx(
        bt.sharpe(bt.giornaliero(c.pct_change().mean(axis=1).iloc[201:402])))


def test_overnight_usa_apertura_vera_e_addebita_entrambi_i_lati():
    c = _prezzi(3)
    c["A"], c["B"] = [80, 100, 130, 120, 90, 100], 100
    s = _oraria("overnight", costi_bps=10)
    s.aperture = c.copy()
    s.aperture["A"] = [80, 100, 110, 110, 120, 95]
    r, _, pos = pf.rendimenti_multi(c, s, {})
    assert r.to_numpy() == pytest.approx([0, .05 - .002, 0, -.002, 0])
    assert pos.A.tolist() == [0, .5, 0, .5, 0]
    # Se manca l'apertura attesa non si vende a un prezzo di un'ora diversa.
    with pytest.raises(ValueError, match="apertura"):
        pf.rendimenti_multi(c.drop(c.index[2]), s, {})


def test_overnight_seduta_abbreviata_senza_conoscere_la_barra_successiva(monkeypatch):
    c = _prezzi(4, (9, 12, 15))
    c = c.drop(c.index[5])  # il secondo giorno manca la barra di chiusura ordinaria
    aperture = c.shift(1).fillna(c) * 1.01

    def yahoo(ticker, colonna="Close", barre="giorno"):
        assert barre == "ora"
        return (aperture if colonna == "Open" else c)[ticker]

    monkeypatch.setattr(bt, "storico_yahoo", yahoo)
    s = _oraria("overnight", costi_bps=0)
    prezzi = pf.carica(s)
    r, _, pos = pf.rendimenti_multi(prezzi, s, {})
    assert r[r.index.hour == 9].to_numpy() == pytest.approx([.01, 0, .01])
    assert pf._trade_multi(pos) == 4
    pd.testing.assert_series_equal(pf.overnight(c.iloc[:4]).A, pf.overnight(c).A.iloc[:4])


@pytest.mark.parametrize("regola, extra", [("paniere_rsi", "stop_pct: 5\nsedute_max: 4"), ("overnight", "")])
def test_cli_verdetto_ripetibile_da_csv(tmp_path, monkeypatch, regola, extra):
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    c = _prezzi(420)
    for t in c.columns:
        pd.DataFrame({"Date": c.index, "Close": c[t], "Open": .5 * (c[t].shift().fillna(c[t]) + c[t])}).to_csv(
            tmp_path / f"{t}.csv", index=False)
    f = tmp_path / "prova.md"
    f.write_text(f"```backtest\nuniverso: [A, B]\nregola: {regola}\nbarre: ora\n{extra}\n```\n")
    esiti = []
    for _ in range(2):
        assert main(["backtest", str(f), "--csv", str(tmp_path)]) == 0
        e = json.loads((tmp_path / "dati" / "backtest" / "prova.json").read_text())
        assert e["verdetto"] == "BOCCIATA"
        if regola == "overnight":
            assert "apertura" in e["note"] and e["fuori_campione"]["trade"] == 672
            assert e["fuori_campione"]["giorni"] == 336
        else:
            assert e["stop_pct"] == 5 and e["sedute_max"] == 4 and "stop" in e["note"].lower()
            assert e["fuori_campione"]["trade"] == 23 and e["fuori_campione"]["giorni"] == 320
        esiti.append(e)
    assert esiti[0] == esiti[1]
    assert f.read_text().count("Barre orarie") == 1
