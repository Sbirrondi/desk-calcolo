import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk.backtest import Strategia


def serie(valori, inizio="2020-01-01"):
    return pd.Series(valori, index=pd.bdate_range(inizio, periods=len(valori)), dtype=float)


def test_compra_e_tieni_senza_costi_segue_il_prezzo_dal_secondo_giorno():
    c = serie([100, 110, 99, 99])
    r, pos = bt.rendimenti(c, Strategia("X", "compra_e_tieni", costi_bps=0), {})
    assert list(np.round(r, 10)) == [0.1, -0.1, 0.0]
    assert (pos == 1).all()


def test_niente_look_ahead_e_costo_una_volta_per_cambio():
    # medie 1 e 2: segnale dalla chiusura del giorno 2 (10 = 10 → fuori), del giorno 3 (12 > 11 → dentro)
    c = serie([10, 10, 12, 15, 15])
    s = Strategia("X", "incrocio_medie", costi_bps=100)
    r, pos = bt.rendimenti(c, s, {"veloce": 1, "lenta": 2})
    # la posizione dei giorni 3, 4, 5 è il segnale dei giorni 2, 3, 4: il +20% del giorno 3 non si prende
    assert list(pos) == [0.0, 1.0, 1.0]
    assert math.isclose(r.iloc[0], 0.0)
    assert math.isclose(r.iloc[1], 15 / 12 - 1 - 0.01)
    assert math.isclose(r.iloc[2], 0.0)


def test_metriche_con_valori_noti():
    r = pd.Series([0.01, -0.01, 0.02, 0.0])
    sd = math.sqrt(sum((x - 0.005) ** 2 for x in r) / 3)
    assert math.isclose(bt.sharpe(r), 0.005 / sd * math.sqrt(252))
    assert math.isclose(bt.max_drawdown(pd.Series([0.1, -0.5, 0.2])), -0.5)
    assert math.isclose(bt.rendimento_annuo(pd.Series([0.0] * 10)), 0.0)


def test_sharpe_probabilistico_e_massimo_atteso():
    assert math.isclose(bt.sharpe_probabilistico(0.0, 100, 0.0, 3.0), 0.5)
    assert bt.sharpe_massimo_atteso(1, 0.04) == 0.0
    # valore calcolato a mano: sqrt(V)*((1-g)*z(1-1/N)+g*z(1-1/(N e)))
    g, nd = 0.5772156649, __import__("statistics").NormalDist()
    atteso = 0.2 * ((1 - g) * nd.inv_cdf(1 - 1 / 10) + g * nd.inv_cdf(1 - 1 / (10 * math.e)))
    assert math.isclose(bt.sharpe_massimo_atteso(10, 0.04), atteso)


def test_lettura_della_strategia():
    s = bt.leggi_strategia("# Idea\n```backtest\nticker: SPY\nregola: rottura\nprove:\n  entrata: [20, 55]\n"
                           "  uscita: [10]\n```\n")
    assert s.combinazioni() == [{"entrata": 20, "uscita": 10}, {"entrata": 55, "uscita": 10}]
    with pytest.raises(ValueError, match="Campi non ammessi"):
        bt.leggi_strategia("```backtest\nticker: SPY\nregola: rottura\ncodice: rm -rf\n```")
    with pytest.raises(ValueError, match="Regola sconosciuta"):
        bt.leggi_strategia("```backtest\nticker: SPY\nregola: magia\n```")
    with pytest.raises(ValueError, match="Manca il blocco"):
        bt.leggi_strategia("niente")


def test_dati_insufficienti():
    e = bt.esamina(serie(np.linspace(100, 120, 300)), Strategia("X", "momento"))
    assert e["verdetto"] == "DATI INSUFFICIENTI"


def _passeggiata(seme, n=252 * 8, deriva=0.0):
    rng = np.random.default_rng(seme)
    return serie(100 * np.cumprod(1 + deriva + rng.normal(0, 0.01, n)))


def test_verdetto_riproducibile_e_rumore_non_promosso():
    s = Strategia("X", "incrocio_medie", prove={"veloce": [10, 20, 50], "lenta": [100, 200]})
    c = _passeggiata(7)
    a, b = bt.esamina(c, s), bt.esamina(c, s)
    assert a["verdetto"] == b["verdetto"] and a["fuori_campione"] == b["fuori_campione"]
    assert a["tentativi"] == 6 and len(a["scelte_walk_forward"]) == bt.FOLD - 1
    assert a["verdetto"] != "PROMOSSA"


def test_rsi_ritorno_e_rottura_producono_posizioni_valide():
    c = _passeggiata(3, n=600)
    for regola in ("rsi_ritorno", "rottura", "momento"):
        r, pos = bt.rendimenti(c, Strategia("X", regola, direzione="long_short"), {})
        assert set(pos.unique()) <= {-1.0, 0.0, 1.0} and len(r) > 100


def test_sezione_sostituita_nel_file(tmp_path):
    f = tmp_path / "s.md"
    f.write_text("# Idea\n\n## Backtest (vecchio)\nroba\n\n## Note\nresta\n", encoding="utf-8")
    e = bt.esamina(_passeggiata(1), Strategia("X", "momento", prove={"finestra": [126, 252]}))
    bt.scrivi_nel_file(f, e, date(2026, 12, 13))
    testo = f.read_text(encoding="utf-8")
    assert testo.count("## Backtest") == 1 and "roba" not in testo and "## Note\nresta" in testo
    assert f"**Verdetto: {e['verdetto']}**" in testo


def test_cli_con_csv(tmp_path, monkeypatch, capsys):
    from desk.cli import main

    c = _passeggiata(5)
    csv = tmp_path / "p.csv"
    pd.DataFrame({"Date": c.index, "Close": c.to_numpy()}).to_csv(csv, index=False)
    f = tmp_path / "strategia.md"
    f.write_text("# Prova\n```backtest\nticker: XYZ\nregola: rottura\n```\n", encoding="utf-8")
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    assert main(["backtest", str(f), "--csv", str(csv)]) == 0
    assert "Verdetto" in capsys.readouterr().out
    assert (tmp_path / "dati" / "backtest" / "strategia.json").is_file()


def test_cli_aggiorna_il_registro_dei_tentativi(tmp_path, monkeypatch):
    """Ogni backtest conta le combinazioni delle schede nel registro, senza aspettare la robustezza."""
    import json

    from desk.cli import main

    c = _passeggiata(5)
    csv = tmp_path / "p.csv"
    pd.DataFrame({"Date": c.index, "Close": c.to_numpy()}).to_csv(csv, index=False)
    f = tmp_path / "strategia.md"
    f.write_text("# Prova\n```backtest\nticker: XYZ\nregola: momento\nprove:\n  finestra: [126, 252]\n```\n",
                 encoding="utf-8")
    reg = tmp_path / "dati" / "backtest" / "registro_varianti.json"
    reg.parent.mkdir(parents=True)
    reg.write_text(json.dumps({"file": {"vecchia": {"combinazioni": 3, "vicini": 4}}, "storia": [], "totale": 7}))
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    assert main(["backtest", str(f), "--csv", str(csv)]) == 0
    d = json.loads(reg.read_text())
    assert d["file"]["strategia"]["combinazioni"] == 2
    assert d["totale"] == 9 and d["storia"][-1]["totale"] == 9


def test_tendenze_persistenti_promuovono_la_rottura():
    rng = np.random.default_rng(0)
    n = 252 * 12
    deriva = np.repeat(rng.choice([0.0015, -0.0015], size=n // 60 + 1), 60)[:n]
    c = serie(100 * np.cumprod(1 + deriva + rng.normal(0, 0.01, n)), "2010-01-01")
    e = bt.esamina(c, Strategia("X", "rottura", direzione="long_short",
                                prove={"entrata": [20, 55], "uscita": [10, 20]}))
    assert e["verdetto"] == "PROMOSSA" and e["fuori_campione"]["trade"] >= bt.TRADE_MINIMI


def test_numeri_in_italiano_nel_motivo():
    e = bt.esamina(_passeggiata(11), Strategia("X", "momento"))
    assert "." not in e["motivo"].replace("...", "")


def test_giudica_vuole_sharpe_vicino_e_drawdown_migliore():
    base = {"trade": 50, "sharpe": 0.6, "max_drawdown": -0.2}
    assert bt.giudica(base, 0.99, {"sharpe": 0.65, "max_drawdown": -0.5})[0] == "PROMOSSA"
    v, m = bt.giudica(base, 0.99, {"sharpe": 0.8, "max_drawdown": -0.5})
    assert v != "PROMOSSA" and "confronto" in m
    v, m = bt.giudica(base, 0.99, {"sharpe": 0.3, "max_drawdown": -0.1})
    assert v != "PROMOSSA" and "drawdown" in m


def test_esecuzione_all_apertura_separa_notte_e_seduta():
    idx = pd.bdate_range("2020-01-01", periods=4)
    c = pd.Series([100.0, 110.0, 121.0, 121.0], index=idx)
    o = pd.Series([100.0, 105.0, 115.0, 121.0], index=idx)
    s = Strategia("X", "compra_e_tieni", costi_bps=0, esecuzione="apertura", aperture=o)
    r, pos = bt.rendimenti(c, s, {})
    # giorno 1: comprato all'apertura (105) → 110; la notte prima non era investito
    assert r.iloc[0] == pytest.approx(110 / 105 - 1)
    # giorno 2: notte 110→115 e seduta 115→121, entrambe investite
    assert r.iloc[1] == pytest.approx((115 / 110 - 1) + (121 / 115 - 1))
    with pytest.raises(ValueError):
        bt.rendimenti(c, Strategia("X", "compra_e_tieni", esecuzione="apertura"), {})
    with pytest.raises(ValueError):
        Strategia("X", "compra_e_tieni", esecuzione="domani")


def _orarie(seme, giorni=520, deriva=0.0004):
    rng = np.random.default_rng(seme)
    ore = [pd.Timestamp(d) + pd.Timedelta(hours=h) for d in pd.bdate_range("2024-01-02", periods=giorni)
           for h in range(10, 17)]
    return pd.Series(100 * np.cumprod(1 + rng.normal(deriva, 0.004, len(ore))), index=pd.DatetimeIndex(ore))


def test_barre_orarie_metriche_giornaliere_e_mai_promossa():
    c = _orarie(1, deriva=0.002)  # tendenza fortissima: supererebbe le soglie
    s = Strategia("SPY", "momento", parametri={"finestra": 70, "salto": 0}, barre="ora", costi_bps=1)
    e = bt.esamina(c, s)
    assert e["fuori_campione"]["giorni"] < 520 and e["barre"] == "ora"
    assert e["verdetto"] != "PROMOSSA"
    assert "Barre orarie" in bt.sezione(e, date(2026, 12, 13))
    corto = bt.esamina(_orarie(2, giorni=200), s)
    assert corto["verdetto"] == "DATI INSUFFICIENTI"
    with pytest.raises(ValueError):
        Strategia("SPY", "momento", barre="ora", esecuzione="apertura")


def test_giornaliero_compone_le_barre():
    idx = pd.DatetimeIndex(["2024-01-02 10:00", "2024-01-02 11:00", "2024-01-03 10:00"])
    r = bt.giornaliero(pd.Series([0.1, 0.1, -0.5], index=idx))
    assert list(r.round(6)) == [0.21, -0.5]


# --- B-022: regola sopra_media ------------------------------------------------------------------------

def test_sopra_media_uguale_a_incrocio_con_veloce_uno():
    c = _passeggiata(11)
    vecchia = Strategia("X", "incrocio_medie", parametri={"veloce": 1, "lenta": 200},
                        prove={"veloce": [1], "lenta": [150, 200, 250]})
    nuova = Strategia("X", "sopra_media", parametri={"finestra": 200}, prove={"finestra": [150, 200, 250]})
    pd.testing.assert_series_equal(bt.sopra_media(c, 200), bt.incrocio_medie(c, 1, 200))
    a, b = bt.esamina(c, vecchia), bt.esamina(c, nuova)
    assert a["verdetto"] == b["verdetto"] and a["fuori_campione"] == b["fuori_campione"]
    assert a["tentativi"] == b["tentativi"] == 3


def test_sopra_media_con_segnale_da_altro_titolo():
    c = serie(np.linspace(100, 50, 300))       # il titolo scende sempre
    rif = serie(np.linspace(50, 100, 300))     # il riferimento sale sempre: segnale sempre long
    s = Strategia("X", "sopra_media", parametri={"finestra": 20}, segnale="RIF", serie_segnale=rif)
    _, pos = bt.rendimenti(c, s, s.parametri)
    assert pos.dropna().eq(1.0).all() and pos.notna().sum() > 250
    senza = Strategia("X", "sopra_media", parametri={"finestra": 20}, segnale="RIF")
    with pytest.raises(ValueError, match="RIF"):
        bt.rendimenti(c, senza, senza.parametri)


def test_lettura_del_campo_segnale():
    s = bt.leggi_strategia("```backtest\nticker: TQQQ\nregola: sopra_media\nparametri: {finestra: 200}\n"
                           "segnale: QQQ\n```")
    assert s.segnale == "QQQ" and s.serie_segnale is None


def test_cli_carica_il_segnale_dal_csv_accanto(tmp_path, monkeypatch, capsys):
    from desk.cli import main

    c = _passeggiata(5)
    for nome in ("XYZ", "RIF"):
        pd.DataFrame({"Date": c.index, "Close": c.to_numpy()}).to_csv(tmp_path / f"{nome}.csv", index=False)
    f = tmp_path / "strategia.md"
    f.write_text("```backtest\nticker: XYZ\nregola: sopra_media\nsegnale: RIF\n```\n", encoding="utf-8")
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    assert main(["backtest", str(f), "--csv", str(tmp_path / "XYZ.csv")]) == 0
    assert "Verdetto" in capsys.readouterr().out


def test_sopra_media_accetta_i_parametri_fissati_prima_del_cambio():
    """Il paper trading ha fissato il 13/12 {veloce: 1, lenta: N}: con la regola nuova vale finestra N."""
    c = _passeggiata(3)
    s = Strategia("X", "sopra_media", parametri={"finestra": 200})
    pd.testing.assert_series_equal(bt.segnale_regola(c, s, {"veloce": 1, "lenta": 150}),
                                   bt.sopra_media(c, 150))


def test_barre_orarie_confronto_dalla_prima_barra_fuori_campione():
    """B-006c: il confronto parte dalla stessa barra della strategia, non dall'inizio della giornata."""
    c = _orarie(3, giorni=503)
    taglio = np.linspace(0, len(c), bt.FOLD + 1, dtype=int)[1]
    assert taglio % 7  # il primo blocco fuori campione comincia a metà seduta
    c.iloc[taglio - 1:] *= 1.2  # salto all'ultima barra ancora in campione
    s = Strategia("SPY", "compra_e_tieni", barre="ora", costi_bps=0)
    e = bt.esamina(c, s)
    assert e["fuori_campione"]["sharpe"] == pytest.approx(e["compra_e_tieni_stesso_periodo"]["sharpe"])
    assert e["fuori_campione"]["max_drawdown"] == pytest.approx(e["compra_e_tieni_stesso_periodo"]["max_drawdown"])


def test_stop_in_perdita_chiude_e_non_rientra_finche_il_segnale_non_si_azzera():
    c = serie([100, 100, 95, 90, 92, 94, 96, 98])
    segnale = pd.Series(1.0, index=c.index)
    segnale.iloc[0] = 0.0  # entra alla chiusura del giorno 1 a 100
    out = bt.applica_uscite(segnale, c, stop_pct=8.0)
    # -10% alla chiusura del giorno 3: esce lì, resta fuori anche se il segnale resta lungo
    assert out.tolist() == [0, 1, 1, 0, 0, 0, 0, 0]
    segnale.iloc[5] = 0.0  # il segnale si azzera: il trade dopo è nuovo
    out = bt.applica_uscite(segnale, c, stop_pct=8.0)
    assert out.tolist() == [0, 1, 1, 0, 0, 0, 1, 1]


def test_uscita_a_tempo_e_stop_sul_corto():
    c = serie([100, 101, 102, 103, 104, 105])
    lungo = pd.Series([0, 1, 1, 1, 1, 1], index=c.index, dtype=float)
    assert bt.applica_uscite(lungo, c, sedute_max=2).tolist() == [0, 1, 1, 0, 0, 0]
    corto = pd.Series([0, -1, -1, -1, -1, -1], index=c.index, dtype=float)
    # corto da 101: alla chiusura del giorno 4 (104) perde il 2,97%, al giorno 5 (105) il 3,96%: stop al 3%
    assert bt.applica_uscite(corto, c, stop_pct=3.0).tolist() == [0, -1, -1, -1, -1, 0]


def test_senza_uscite_il_segnale_non_cambia_e_il_blocco_le_legge():
    c = serie([100, 90, 80, 70])
    s = pd.Series([1.0, 1, 1, 1], index=c.index)
    assert bt.applica_uscite(s, c).tolist() == s.tolist()
    testo = "```backtest\nticker: SPY\nregola: compra_e_tieni\nstop_pct: 8\nsedute_max: 20\n```"
    st = bt.leggi_strategia(testo)
    assert (st.stop_pct, st.sedute_max) == (8, 20)
    with pytest.raises(ValueError):
        Strategia(ticker="SPY", regola="compra_e_tieni", stop_pct=-1)


def test_lo_stop_entra_nei_rendimenti():
    c = serie([100, 100, 90, 80, 70])
    s = Strategia(ticker="X", regola="compra_e_tieni", costi_bps=0, stop_pct=5)
    r, pos = bt.rendimenti(c, s, {})
    # entra alla chiusura del giorno 0, perde il 10% il giorno 2 ed esce: poi fuori
    assert pos.tolist() == [1, 1, 0, 0]
    assert r.iloc[1] == pytest.approx(-0.10) and r.iloc[2:].abs().sum() == 0


def test_confronto_a_pari_esposizione_scala_il_compra_e_tieni():
    """Proposta della fucina del 16/12: un filtro fuori mercato metà del tempo batte il compra e tieni sul drawdown
    quasi gratis; il verdetto mostra anche il compra e tieni scalato all'esposizione media (diagnostico)."""
    e = bt.esamina(_passeggiata(3, deriva=0.0003), Strategia("X", "momento"))
    pe, o, b = e["compra_e_tieni_pari_esposizione"], e["fuori_campione"], e["compra_e_tieni_stesso_periodo"]
    assert 0 < pe["quota"] < 1
    assert abs(pe["quota"] - e["esposizione_media"]) < 1e-12
    assert pe["max_drawdown"] > b["max_drawdown"]  # meno esposto, drawdown più piccolo
    assert abs(pe["sharpe"] - b["sharpe"]) < 1e-9  # a tasso zero lo Sharpe non cambia con la scala
    testo = bt.sezione(e, date(2026, 12, 16))
    assert "Compra e tieni a pari esposizione" in testo and "non cambia il verdetto" in testo


def test_pari_esposizione_usa_il_valore_assoluto_della_posizione():
    pos = pd.Series([1.0, -1.0, 0.0, 0.5])
    assert bt.esposizione_media(pos) == pytest.approx(0.625)


def test_avviso_indice_solo_se_lo_sharpe_e_sotto_il_confronto_a_pari_esposizione():
    """CEO 22/12: per la promozione conta anche l'indice alla stessa esposizione media, come avviso."""
    assert bt.avviso_indice({"sharpe": 0.8}, ("x", {"sharpe": 0.7}), ("y", None)) is None
    testo = bt.avviso_indice({"sharpe": 0.8}, ("x", {"sharpe": 0.7}), ("mix fisso", {"sharpe": 0.9}))
    assert testo.startswith("non batte l'indice") and "mix fisso" in testo and "x (" not in testo
    assert bt.avviso_indice({"sharpe": float("nan")}, ("x", {"sharpe": 0.9})) is None


def test_l_avviso_indice_entra_nel_verdetto_senza_cambiarlo():
    e = bt.esamina(_passeggiata(3, deriva=0.0003), Strategia("X", "momento"))
    atteso = e["fuori_campione"]["sharpe"] < e["compra_e_tieni_pari_esposizione"]["sharpe"]
    assert (e["avviso_indice"] is not None) == atteso
    if atteso:
        assert "Avviso: non batte l'indice" in bt.sezione(e, date(2026, 12, 22))
