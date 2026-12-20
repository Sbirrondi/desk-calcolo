"""B-035. T-bill gratuiti, solo su dati sintetici e sul capitale libero."""
import json
import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import portafogli as pf
from desk import robustezza
from desk.cli import main


GIORNI = pd.bdate_range("2019-01-02", periods=1000)
TASSO = pd.Series(5.0, index=GIORNI)
TITOLO = pd.Series(100.0, index=GIORNI)
INTERESSE = 1.05 ** (1 / 252) - 1
CASSA = {"liquidita": "fred:DTB3", "serie_liquidita": TASSO}


def test_liquidita_al_cinque_non_promuove_una_strategia_sempre_fuori():
    s = bt.Strategia("X", "sopra_media", parametri={"finestra": 3}, **CASSA)
    e = bt.esamina(TITOLO, s)
    assert e["verdetto"] == "BOCCIATA"
    assert e["tasso_privo_di_rischio"] == s.liquidita
    for scheda in [e["fuori_campione"], e["compra_e_tieni_pari_esposizione"]]:
        assert scheda["rendimento_annuo"] == pytest.approx(0.05)
        assert math.isnan(scheda["sharpe"])
    assert math.isnan(e["sharpe_deflazionato"])
    assert all(math.isnan(x["sharpe_blocco"]) for x in e["scelte_walk_forward"])
    assert all(math.isnan(x["sharpe"]) for x in e["combinazioni"])
    testo = bt.sezione(e, date(2026, 12, 16))
    assert "DTB3" in testo and "eccesso" in testo and "tasso zero" not in testo
    s.serie_liquidita = pd.Series(np.linspace(1, 10, len(TITOLO)), index=GIORNI)
    prova = robustezza.esamina(TITOLO, s, s.parametri, 4)
    for k in ("sharpe_scelta", "sharpe_fuori_campione", "sharpe_costi_doppi", "sharpe_deflazionato_desk"):
        assert math.isnan(prova[k])


def test_senza_opzione_tasso_zero_anche_con_dati_presenti():
    s = bt.Strategia("X", "sopra_media", serie_liquidita=TASSO)
    e = bt.esamina(TITOLO, s)
    assert e["tasso_privo_di_rischio"] == "zero (dichiarato)"
    assert e["fuori_campione"]["rendimento_annuo"] == 0
    assert e["compra_e_tieni_pari_esposizione"]["rendimento_annuo"] == 0
    assert e["verdetto"] == "BOCCIATA"


def test_csv_locale_ritarda_di_due_giorni_e_usa_solo_il_tasso_gia_noto(tmp_path):
    s = bt.leggi_strategia("```backtest\nticker: X\nregola: sopra_media\nliquidita: fred:DTB3\n```")
    file = tmp_path / "fred_DTB3.csv"
    file.write_text("observation_date,DTB3\n2019-01-01,5\n2019-01-07,9\n2019-01-08,.\n")
    bt.carica_segnale(s, tmp_path)
    r, _ = bt.rendimenti(TITOLO[:10], s, {"finestra": 2})
    assert r.loc["2019-01-09"] == pytest.approx(INTERESSE)
    assert r.loc["2019-01-10"] == pytest.approx(1.09 ** (1 / 252) - 1)


@pytest.mark.parametrize("scheda, file", [("ticker: X\nregola: sopra_media", "X.csv"),
                                           ("universo: [X]\nregola: calendario", ".")])
def test_cli_solo_csv_sia_per_titolo_che_per_universo(tmp_path, monkeypatch, capsys, scheda, file):
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    f = tmp_path / "prova.md"
    f.write_text(f"```backtest\n{scheda}\nliquidita: fred:DTB3\n```\n")
    TITOLO.to_csv(tmp_path / "X.csv", header=["Close"], index_label="Date")
    assert main(["backtest", str(f), "--csv", str(tmp_path / file)]) != 0
    assert "fred_DTB3.csv" in capsys.readouterr().err
    TASSO.to_csv(tmp_path / "fred_DTB3.csv", header=["DTB3"], index_label="observation_date")
    assert main(["backtest", str(f), "--csv", str(tmp_path / file)]) == 0
    e = json.loads((tmp_path / "dati" / "backtest" / "prova.json").read_text())
    assert e["tasso_privo_di_rischio"] == "fred:DTB3"
    assert e["compra_e_tieni_pari_esposizione"]["rendimento_annuo"] > 0
    assert "eccesso" in f.read_text()


def test_portafoglio_csv_non_tratta_dtb3_come_titolo(tmp_path):
    s = bt.leggi_strategia("```backtest\nuniverso: [X]\nregola: calendario\ncosti_bps: 0\nliquidita: fred:DTB3\n```")
    TITOLO.to_csv(tmp_path / "X.csv", header=["Close"], index_label="Date")
    TASSO.to_csv(tmp_path / "fred_DTB3.csv", header=["Close"], index_label="Date")
    prezzi = pf.carica(s, tmp_path)
    assert list(prezzi.columns) == ["X"]
    r, lordo, _ = pf.rendimenti_multi(prezzi, s, {})
    assert r[lordo == 1].eq(0).all()
    assert r.loc["2020-03-02"] == pytest.approx(INTERESSE)


def test_fonte_invalida_o_serie_non_caricata_falliscono():
    with pytest.raises(ValueError, match="liquidita"):
        bt.Strategia("X", "sopra_media", liquidita="altra")
    with pytest.raises(ValueError, match="liquidita"):
        pf.StrategiaMulti(["X"], "calendario", liquidita="altra")
    with pytest.raises(ValueError, match="DTB3"):
        bt.rendimenti(TITOLO, bt.Strategia("X", "sopra_media", liquidita="fred:DTB3"), {})


def test_incassa_solo_la_quota_libera_dopo_stop_o_con_posizioni_corte():
    c = pd.DataFrame({"A": [100, 100, 80, 80], "B": [100] * 4}, index=GIORNI[:4])
    s = pf.StrategiaMulti(["A", "B"], "pesi_uguali", stop_pct=10, costi_bps=0, **CASSA)
    r, lordo, _ = pf.rendimenti_multi(c, s, {})
    assert lordo.tolist() == [1, 1, 0.5]
    assert list(r) == pytest.approx([0, -0.10, INTERESSE / 2])
    s = bt.Strategia("X", "sopra_media", direzione="long_short", costi_bps=0, **CASSA)
    r, _ = bt.rendimenti(TITOLO, s, {})
    assert r.eq(0).all()


def test_apertura_remunera_la_posizione_della_notte():
    c = pd.Series([100, 100, 105, 104, 104, 104], index=GIORNI[:6])
    s = bt.Strategia("X", "sopra_media", costi_bps=0, esecuzione="apertura", aperture=c, **CASSA)
    r, pos = bt.rendimenti(c, s, {"finestra": 2})
    assert list(pos) == [0, 1, 0, 0]
    assert list(r) == pytest.approx([INTERESSE, INTERESSE, 0, INTERESSE])


@pytest.mark.parametrize("con_tasso", [False, True])
def test_confronto_multi_su_stesse_date_e_stessa_quota_lorda(con_tasso):
    c = pd.DataFrame({"A": TITOLO + np.sin(np.arange(len(TITOLO))), "B": TITOLO})
    s = pf.StrategiaMulti(["A", "B"], "calendario", leva_max=0.5, **(CASSA if con_tasso else {}))
    e = pf.esamina_multi(c, s)
    pe = e["compra_e_tieni_pari_esposizione"]
    q = pe["quota"]
    assert q == pytest.approx(e["fuori_campione"]["esposizione_lorda_media"])
    assert 0 < q < 0.5
    rf = INTERESSE if con_tasso else 0
    rif = c.pct_change().mean(axis=1).loc[pe["dal"]:pe["al"]]
    assert pe["rendimento_annuo"] == pytest.approx(bt.rendimento_annuo(rif * q + (1 - q) * rf))
    assert pe["sharpe"] == pytest.approx(bt.sharpe(rif - rf))
    assert "Pesi uguali a pari esposizione" in bt.sezione(e, date(2026, 12, 16))


def test_selezione_e_dsr_sottraggono_tasso_variabile_su_tutte_le_sedute():
    c = TITOLO + np.sin(np.arange(len(TITOLO)))
    tasso = pd.Series(np.linspace(1, 10, len(c)), index=c.index)
    s = bt.Strategia("X", "sopra_media", prove={"finestra": [2, 5]}, liquidita="fred:DTB3",
                     serie_liquidita=tasso)
    e = bt.esamina(c, s)
    rf = (1 + tasso.shift(1) / 100) ** (1 / 252) - 1

    def sr(campione, p):
        r, _ = bt.rendimenti(campione, s, p)
        return bt.sharpe(r - rf.loc[r.index])

    for scelta in e["scelte_walk_forward"]:
        is_ = c[c.index < scelta["dal"]]
        assert scelta["parametri"] == max(s.combinazioni(), key=lambda p: sr(is_, p))
    r, _, _ = bt.walk_forward(c, s)
    ecc = r - rf.loc[r.index]
    assert e["fuori_campione"]["sharpe"] == pytest.approx(bt.sharpe(ecc))
    prove = [sr(c, p) for p in s.combinazioni()]
    assert e["sharpe_deflazionato"] == pytest.approx(bt.sharpe_deflazionato(ecc, len(prove), prove))


def test_orarie_una_volta_per_seduta_sulla_cassa_della_notte():
    ore = GIORNI[:500].repeat(3) + pd.to_timedelta([9, 10, 11] * 500, unit="h")
    c = pd.Series(100.0, index=ore)
    s = bt.Strategia("X", "sopra_media", barre="ora", parametri={"finestra": 2}, **CASSA)
    r, _ = bt.rendimenti(c, s, s.parametri)
    assert list(r.iloc[:4]) == pytest.approx([0, INTERESSE, 0, 0])
    e = bt.esamina(c, s)
    assert e["fuori_campione"]["rendimento_annuo"] == pytest.approx(0.05)
    assert math.isnan(e["fuori_campione"]["sharpe"])


def test_portafoglio_orario_esclude_la_notte_gia_in_campione():
    # 1506 barre, il test parte alla seconda barra della seduta 101.
    ore = GIORNI[:502].repeat(3) + pd.to_timedelta([9, 10, 11] * 502, unit="h")
    c = pd.DataFrame({"X": 100.0, "Y": 200.0}, index=ore)
    s = pf.StrategiaMulti(["X", "Y"], "paniere_rsi", barre="ora", **CASSA)
    e = pf.esamina_multi(c, s)
    assert e["esposizione_media"] == 0
    for scheda in [e["fuori_campione"], e["compra_e_tieni_pari_esposizione"]]:
        assert scheda["rendimento_annuo"] == pytest.approx(1.05 ** (401 / 402) - 1)
        assert math.isnan(scheda["sharpe"])
    assert math.isnan(e["sharpe_deflazionato"])
