import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import portafogli as pf


def giorni(n, inizio="2010-01-04"):
    return pd.bdate_range(inizio, periods=n)


def prezzi(rendimenti, inizio="2010-01-04"):
    r = np.asarray(rendimenti, dtype=float)
    return pd.Series(100 * np.cumprod(1 + r), index=giorni(len(r), inizio))


def universo(seme, n=252 * 8, derive=(0.0, 0.0, 0.0), vol=0.01):
    rng = np.random.default_rng(seme)
    return pd.DataFrame({f"T{i}": prezzi(rng.normal(d, vol, n)) for i, d in enumerate(derive)})


def blocco(**k):
    return pf.StrategiaMulti(**{"universo": ["T0", "T1", "T2"], "regola": "pesi_uguali", **k})


def test_pesi_uguali_senza_look_ahead_e_costo_iniziale():
    c = pd.DataFrame({"A": prezzi([0, 0.10, 0.0, 0.0]), "B": prezzi([0, -0.02, 0.04, 0.0])})
    s = pf.StrategiaMulti(universo=["A", "B"], regola="pesi_uguali", costi_bps=100)
    r, lordo, pos = pf.rendimenti_multi(c, s, {})
    # il peso fissato sulla chiusura del giorno 0 vale dal giorno 1; costo 1% sull'apertura
    assert r.iloc[0] == pytest.approx(0.5 * 0.10 + 0.5 * -0.02 - 0.01)
    # Dopo la prima barra i due titoli valgono 55 e 49. Per tornare 50/50 vendo e compro 3 su 104.
    assert r.iloc[1] == pytest.approx(0.5 * 0.04 - 0.01 * 6 / 104)
    assert (lordo == 1).all()


def test_i_segnali_con_il_cappello_non_si_comprano():
    c = universo(1, n=300)
    c["^VIX"] = 20.0
    s = pf.StrategiaMulti(universo=["T0", "T1", "T2", "^VIX"], regola="pesi_uguali")
    _, _, pos = pf.rendimenti_multi(c, s, {})
    assert (pos["^VIX"] == 0).all()


def test_momento_relativo_sceglie_chi_sale_e_ribilancia_a_scadenza():
    c = universo(2, derive=(0.004, 0.0, -0.004))
    p = pf.momento_relativo(c, finestra=250, salto=0, primi=1, ribilancio=21).dropna()
    assert p["T0"].mean() > 0.9
    cambi = (p.diff().abs().sum(axis=1) > 0).sum()
    assert cambi <= len(p) / 21 + 1
    ls = pf.momento_relativo(c, finestra=60, salto=0, primi=1, ribilancio=1).dropna()
    assert ls["T2"].mean() < -0.9  # il peggiore è venduto
    assert ls.abs().sum(axis=1).max() == pytest.approx(2.0)


def test_momento_doppio_va_nel_rifugio_quando_tutto_scende():
    c = universo(3, derive=(-0.001, -0.002, 0.0001), vol=0.002)
    c.columns = ["A", "B", "BIL"]
    p = pf.momento_doppio(c, finestra=120, rifugio="BIL", ribilancio=1).dropna()
    assert p["BIL"].iloc[-200:].mean() > 0.95
    assert p.sum(axis=1).round(9).eq(1).all()


def test_tendenza_lunga_su_chi_sale_e_corta_su_chi_scende_con_pesi_inversi_alla_vol():
    rng = np.random.default_rng(4)
    n = 600
    c = pd.DataFrame({"SU": prezzi(rng.normal(0.003, 0.01, n)), "GIU": prezzi(rng.normal(-0.006, 0.03, n))})
    p = pf.tendenza(c, finestra=100, ribilancio=1).dropna()
    assert (p["SU"].iloc[-100:] > 0).mean() > 0.9 and (p["GIU"].iloc[-100:] < 0).mean() > 0.9
    assert p["SU"].abs().mean() > 2 * p["GIU"].abs().mean()  # meno volatile, più peso
    assert p.abs().sum(axis=1).round(9).eq(1).all()


def test_coppia_guadagna_su_uno_spread_che_torna_alla_media():
    rng = np.random.default_rng(5)
    n = 252 * 6
    b = np.cumsum(rng.normal(0, 0.01, n))
    ou = np.zeros(n)
    for i in range(1, n):
        ou[i] = 0.9 * ou[i - 1] + rng.normal(0, 0.01)
    idx = giorni(n)
    c = pd.DataFrame({"A": 100 * np.exp(b + ou), "B": 100 * np.exp(b)}, index=idx)
    s = pf.StrategiaMulti(universo=["A", "B"], regola="coppia", direzione="long_short", costi_bps=5)
    r, _, pos = pf.rendimenti_multi(c, s, {"finestra": 60, "entrata": 1.5, "uscita": 0.3})
    assert bt.sharpe(r) > 1.0
    assert ((pos["A"] * pos["B"]) <= 1e-12).all()  # sempre una gamba lunga e una corta
    with pytest.raises(ValueError):
        pf.coppia(universo(1, n=100))


def test_svolta_mese_investe_solo_a_cavallo_del_mese():
    c = universo(6, n=300)
    p = pf.svolta_mese(c, prima=1, dopo=2)
    tenuto = p.shift(1)["T0"]  # il peso vale il giorno dopo
    mese = pd.Series(c.index.to_period("M"), index=c.index)
    pos = mese.groupby(mese).cumcount()
    fondo = mese.groupby(mese).cumcount(ascending=False)
    attesi = ((pos < 2) | (fondo < 1)).astype(float) / 3
    confronta = tenuto.iloc[1:-1]
    assert np.allclose(confronta, attesi.iloc[1:-1])


def test_struttura_vix_esce_in_backwardation():
    idx = giorni(10)
    vix = pd.Series([15, 15, 15, 25, 25, 15, 15, 15, 15, 15], index=idx, dtype=float)
    c = pd.DataFrame({"SVXY": 50.0, "^VIX": vix, "^VIX3M": 20.0}, index=idx)
    p = pf.struttura_vix(c, soglia=0.95, uscita=1.0)
    assert list(p["SVXY"]) == [1, 1, 1, 0, 0, 1, 1, 1, 1, 1]
    assert (p["^VIX"] == 0).all()


def test_vol_obiettivo_avvicina_la_volatilita_realizzata():
    c = universo(7, derive=(0.0005, 0.0005, 0.0005), vol=0.03)
    s = blocco(vol_obiettivo=0.10, leva_max=1.0)
    r, lordo, _ = pf.rendimenti_multi(c, s, {})
    vol = r.std() * math.sqrt(252)
    assert 0.07 < vol < 0.13
    assert lordo.max() <= 1.0 + 1e-9


def test_rumore_non_promosso_e_verdetto_riproducibile():
    c = universo(8)
    s = pf.StrategiaMulti(universo=["T0", "T1", "T2"], regola="momento_relativo",
                          prove={"finestra": [60, 120], "primi": [1, 2]}, parametri={"salto": 0})
    e1, e2 = pf.esamina_multi(c, s), pf.esamina_multi(c, s)
    assert e1["verdetto"] != "PROMOSSA"
    assert e1["motivo"] == e2["motivo"] and e1["tentativi"] == 4
    assert "Pesi uguali" in bt.sezione(e1, pd.Timestamp("2026-12-13").date())


def test_allinea_usa_i_feriali_e_parte_quando_ci_sono_tutti():
    tutti = pd.date_range("2020-01-01", periods=40, freq="D")
    cripto = pd.Series(np.arange(40, dtype=float) + 1, index=tutti)
    azione = pd.Series(1.0, index=pd.bdate_range("2020-01-10", periods=20))
    c = pf.allinea({"BTC-USD": cripto, "SPY": azione})
    assert (c.index.day_of_week < 5).all()
    assert c.index[0] == pd.Timestamp("2020-01-10")


def test_lettura_del_blocco_con_universo():
    testo = """```backtest
universo: [SPY, TLT, BIL]
regola: momento_doppio
parametri: {rifugio: BIL}
prove: {finestra: [126, 252]}
vol_obiettivo: 0.1
```"""
    s = bt.leggi_strategia(testo)
    assert isinstance(s, pf.StrategiaMulti) and len(s.combinazioni()) == 2
    with pytest.raises(ValueError):
        bt.leggi_strategia(testo.replace("vol_obiettivo: 0.1", "segreto: 1"))
    with pytest.raises(ValueError):
        bt.leggi_strategia(testo.replace("momento_doppio", "magia"))


def test_dati_insufficienti_per_storia_corta():
    e = pf.esamina_multi(universo(9, n=300), blocco())
    assert e["verdetto"] == "DATI INSUFFICIENTI"


def test_cli_con_cartella_di_csv(tmp_path, monkeypatch, capsys):
    from desk.cli import main

    c = universo(10, n=252 * 5)
    cartella = tmp_path / "csv"
    cartella.mkdir()
    for t in c.columns:
        pd.DataFrame({"Date": c.index, "Close": c[t].to_numpy()}).to_csv(cartella / f"{t}.csv", index=False)
    f = tmp_path / "s.md"
    f.write_text("# prova\n\n```backtest\nuniverso: [T0, T1, T2]\nregola: tendenza\nparametri: {finestra: 60}\n```\n",
                 encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    assert main(["backtest", str(f), "--csv", str(cartella)]) == 0
    assert "## Backtest" in f.read_text(encoding="utf-8")
    assert "Verdetto" in capsys.readouterr().out


def test_paniere_rsi_quote_fisse_per_simbolo():
    c = universo(11, n=600, derive=(0.0005, 0.0005, 0.0005), vol=0.015)
    p = pf.paniere_rsi(c, entrata=20, uscita=60, filtro=50).dropna()
    singolo = bt.rsi_ritorno(c["T0"], periodo=2, entrata=20, uscita=60, filtro=50).dropna()
    assert np.allclose(p["T0"], singolo.reindex(p.index) / 3)
    assert p.abs().sum(axis=1).max() <= 1 + 1e-9


def test_curva_settimanale_e_combinazioni_nel_verdetto():
    c = universo(12)
    s = pf.StrategiaMulti(universo=["T0", "T1", "T2"], regola="tendenza", prove={"finestra": [60, 120]})
    e = pf.esamina_multi(c, s)
    cv = e["curva_fuori_campione"]
    assert len(cv["date"]) == len(cv["strategia"]) == len(cv["confronto"]) > 100
    assert [x["parametri"]["finestra"] for x in e["combinazioni"]] == [60, 120]
    import json
    json.dumps(e, default=str)


def test_indice_dichiarato_negoziabile_si_compra_e_fa_da_confronto():
    idx = giorni(10)
    vix = pd.Series([15, 15, 15, 25, 25, 15, 15, 15, 15, 15], index=idx, dtype=float)
    put = pd.Series(np.linspace(100, 110, 10), index=idx)
    c = pd.DataFrame({"^PUT": put, "^VIX": vix, "^VIX3M": 20.0}, index=idx)
    s = pf.StrategiaMulti(universo=["^PUT", "^VIX", "^VIX3M"], regola="struttura_vix", negoziabili=["^PUT"])
    _, _, pos = pf.rendimenti_multi(c, s, {"soglia": 0.95})
    assert pos["^PUT"].max() == 1 and (pos["^VIX"] == 0).all()
    with pytest.raises(ValueError):
        pf.StrategiaMulti(universo=["SPY"], regola="pesi_uguali", negoziabili=["^PUT"])


def _stagioni(anni: int = 8) -> pd.DataFrame:
    """A sale solo a gennaio, B sale solo a luglio, C piatto: prezzi giornalieri feriali."""
    idx = pd.bdate_range("2000-01-03", periods=anni * 261)
    mese = idx.month
    ra = np.where(mese == 1, 0.004, 0.0)
    rb = np.where(mese == 7, 0.004, 0.0)
    return pd.DataFrame({"A": 100 * np.cumprod(1 + ra), "B": 100 * np.cumprod(1 + rb),
                         "C": np.full(len(idx), 100.0)}, index=idx)


def test_stagionalita_sceglie_chi_rende_di_piu_nello_stesso_mese():
    c = _stagioni()
    p = pf.stagionalita(c, primi=1, anni_min=5)
    # l'ultimo giorno di dicembre del 2006 si decide gennaio 2007: A
    fine_dic = c.index[(c.index.year == 2006) & (c.index.month == 12)][-1]
    assert p.loc[fine_dic, "A"] == 1.0 and p.loc[fine_dic, ["B", "C"]].sum() == 0.0
    # dentro luglio 2007 si tiene B
    luglio = c.index[(c.index.year == 2007) & (c.index.month == 7)][5]
    assert p.loc[luglio, "B"] == 1.0
    # due gambe: pesi a metà
    p2 = pf.stagionalita(c, primi=2, anni_min=5)
    assert p2.loc[luglio].sum() == pytest.approx(1.0) and p2.loc[luglio, "B"] == 0.5


def test_stagionalita_non_guarda_avanti_e_aspetta_gli_anni_minimi():
    c = _stagioni()
    p = pf.stagionalita(c, primi=1, anni_min=5)
    # nei primi 5 anni non c'è abbastanza storia: niente pesi
    assert p.loc[:"2004-12-01"].fillna(0).abs().sum().sum() == 0
    # cambiare il futuro non cambia i pesi del passato
    c2 = c.copy()
    c2.loc["2006-06-01":, "C"] = c2.loc["2006-06-01":, "C"] * np.linspace(1, 5, len(c2.loc["2006-06-01":]))
    p2 = pf.stagionalita(c2, primi=1, anni_min=5)
    pd.testing.assert_frame_equal(p.loc[:"2006-05-30"], p2.loc[:"2006-05-30"])
    assert "stagionalita" in pf.REGOLE_MULTI


def test_confronto_con_i_pesi_medi_fissi_della_strategia():
    """CEO 22/12: per le rotazioni l'indice alla stessa esposizione è il mix fisso con i pesi medi."""
    e = pf.esamina_multi(universo(4, derive=(0.0004, 0.0, -0.0002)), blocco(regola="tendenza", prove={"finestra": [60, 120]}))
    pm = e["compra_e_tieni_pesi_medi"]
    assert pm is not None and 0 < pm["quota"] <= 1 + 1e-9
    assert abs(sum(abs(v) for v in pm["pesi"].values()) - pm["quota"]) < 1e-9
    assert "avviso_indice" in e
    assert "Pesi medi fissi della strategia" in bt.sezione(e, date(2026, 12, 22))


def test_un_segnale_datato_in_un_giorno_di_borsa_chiusa_non_crea_una_seduta_finta():
    """B-176: il dato FINRA del giorno prima di una festa, spostato di un giorno lavorativo, cadeva sulla festa; la
    riga si riempiva col prezzo del giorno prima e il motore eseguiva alla chiusura del giorno stesso del dato."""
    prezzi = pd.Series([100.0, 101.0, 102.0], index=pd.to_datetime(["2024-07-03", "2024-07-05", "2024-07-08"]))
    segnale = pd.Series([0.5, 0.6], index=pd.to_datetime(["2024-07-04", "2024-07-05"]))  # 4/7 borsa chiusa
    c = pf.allinea({"SPY": prezzi, "finra:SPY": segnale})
    assert list(c.index.strftime("%m-%d")) == ["07-05", "07-08"]
    assert c["finra:SPY"].tolist() == [0.6, 0.6]
