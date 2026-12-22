import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import portafogli as pf


def test_gap_ritorno_compra_il_gap_giu_e_chiude_a_fine_giornata():
    ore = [f"2026-12-0{g} {h}:30" for g in (1, 2, 3) for h in range(9, 16)]
    c = pd.Series([100.0] * 7 + [98.0, 98.5, 99, 99, 99, 99, 99.5] + [101.0] * 7, index=pd.to_datetime(ore))
    s = bt.gap_ritorno(c, soglia=0.5)
    assert (s.iloc[:7] == 0).all()
    assert (s.iloc[7:13] == 1).all() and s.iloc[13] == 0  # giorno 2: gap -2%, lungo fino all'ultima barra
    assert (s.iloc[14:20] == -1).all() and s.iloc[20] == 0  # giorno 3: gap +1,5% sulla chiusura 99,5
    with pytest.raises(ValueError):
        bt.gap_ritorno(pd.Series(1.0, index=pd.bdate_range("2026-01-01", periods=5)))


def test_calendario_scavalca_l_anno():
    idx = pd.bdate_range("2025-12-01", "2026-02-27")
    c = pd.DataFrame({"AAA": 1.0, "BBB": 2.0}, index=idx)
    w = pf.calendario(c, inizio="12-15", fine="01-31")
    assert w.loc["2025-12-12"].sum() == 0 and w.loc["2025-12-15"].tolist() == [0.5, 0.5]
    assert w.loc["2026-01-30"].sum() == 1 and w.loc["2026-02-02"].sum() == 0


def test_premio_volatilita_esce_quando_la_realizzata_supera_l_implicita():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2020-01-01", periods=200)
    r = np.r_[rng.normal(0, 0.005, 100), rng.normal(0, 0.04, 100)]
    c = pd.DataFrame({"SPY": 100 * np.exp(np.cumsum(r)), "^VIX": 20.0}, index=idx)
    c["^GSPC"] = c["SPY"]
    w = pf.premio_volatilita(c, finestra=20)
    assert w["SPY"].iloc[60:100].eq(1).all() and w["SPY"].iloc[150:].eq(0).all()
    assert w[["^VIX", "^GSPC"]].fillna(0).eq(0).all().all()


def test_regime_macro_rischio_o_rifugio():
    idx = pd.bdate_range("2020-01-01", periods=400)
    tensione = np.r_[np.linspace(1, 0, 300), np.linspace(0, 3, 100)]
    c = pd.DataFrame({"SPY": np.linspace(100, 200, 400), "IEF": 100.0, "fred:NFCI": tensione}, index=idx)
    w = pf.regime_macro(c, rischio="SPY", rifugio="IEF", finestra=100, media=50, soglia=1.0)
    assert w.loc[idx[250], "SPY"] == 1 and w.loc[idx[399], "SPY"] == 0 and w.loc[idx[399], "IEF"] == 1
    assert (w.dropna().sum(axis=1) == 1).all()


def test_allinea_non_inventa_giorni_dopo_l_ultimo_prezzo():
    prezzi = pd.Series(1.0, index=pd.bdate_range("2026-01-01", "2026-03-31"))
    ritardato = pd.Series(2.0, index=pd.bdate_range("2026-01-01", "2026-04-15"))  # dato FRED spostato in avanti
    c = pf.allinea({"SPY": prezzi, "fred:NFCI": ritardato})
    assert c.index.max() == pd.Timestamp("2026-03-31")


def test_segnale_soglia_entra_ed_esce_con_isteresi():
    idx = pd.bdate_range("2020-01-01", periods=300)
    pc = np.r_[np.full(200, 0.6), np.full(30, 1.2), np.full(70, 0.6)] + np.random.default_rng(0).normal(0, 0.02, 300)
    c = pd.DataFrame({"SPY": 100.0, "cboe:equitypc": pc}, index=idx)
    w = pf.segnale_soglia(c, media=5, finestra=100, entrata=4, uscita=0.0)
    assert w["SPY"].iloc[150:200].eq(0).all() and w["SPY"].iloc[205:225].eq(1).all()
    assert w["SPY"].iloc[-1] == 0 and w["cboe:equitypc"].fillna(0).eq(0).all()
    contr = pf.segnale_soglia(c, media=5, finestra=100, entrata=4, uscita=0.0, verso=-1)
    assert contr["SPY"].iloc[205:225].eq(0).all()


def test_insider_grappolo_tiene_per_la_tenuta():
    idx = pd.bdate_range("2020-01-01", periods=100)
    c = pd.DataFrame({"AAA": 10.0, "BBB": 20.0, "insider:AAA": 0.0, "insider:BBB": 0.0}, index=idx)
    c.loc[idx[10], "insider:AAA"] = 3
    c.loc[idx[20], "insider:BBB"] = 2
    w = pf.insider_grappolo(c, minimo=2, tenuta=15)
    assert w.loc[idx[9], ["AAA", "BBB"]].sum() == 0
    assert w.loc[idx[12], "AAA"] == 1 and w.loc[idx[22], "AAA"] == 0.5 and w.loc[idx[22], "BBB"] == 0.5
    assert w.loc[idx[30], "AAA"] == 0 and w.loc[idx[30], "BBB"] == 1


def test_fonti_cboe_aaii_e_archivio_insider(tmp_path):
    import io
    import zipfile
    from datetime import date

    from desk import fonti_quant as fq
    from desk import storici_insider as si

    cboe = ("Avvertenza CBOE\nAltro testo\nDATE,CALLS,PUTS,TOTAL,P/C Ratio\n"
            "11/1/2006,100,60,160,0.60\n11/2/2006,100,80,180,0.80\n")
    s = fq.serie_cboe_da_csv(cboe)
    assert s.index[0] == pd.Timestamp("2006-11-02") and s.iloc[-1] == 0.8
    aaii = pd.DataFrame([["titolo", None, None, None], [pd.Timestamp("2024-01-03"), 0.5, 0.2, 0.3],
                         [pd.Timestamp("2024-01-10"), 0.3, 0.2, 0.5]])
    sp = fq.serie_aaii(aaii)
    assert sp.loc["2024-01-04"] == pytest.approx(0.2) and sp.loc["2024-01-11"] == pytest.approx(-0.2)

    def zip_trimestre():
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\tISSUERTRADINGSYMBOL\n"
                       "a1\t02-JAN-2024\tAAA\na2\t03-JAN-2024\tAAA\na3\t04-JAN-2024\tBBB\n")
            z.writestr("REPORTINGOWNER.tsv", "ACCESSION_NUMBER\tRPTOWNERCIK\na1\t1\na2\t2\na3\t3\n")
            z.writestr("NONDERIV_TRANS.tsv", "ACCESSION_NUMBER\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\n"
                       "a1\tP\t100\t10\na2\tP\t50\t10\na3\tS\t10\t10\n")
        return b.getvalue()

    fatti = si.aggiorna(tmp_path, lambda url: zip_trimestre(), oggi=date(2006, 4, 15))
    assert fatti["fatti"] == ["2006q1"] and fatti["fino_al"] == "2006q1"
    df, fine = si.leggi(tmp_path)
    assert set(df["ticker"]) == {"AAA"} and fine == pd.Timestamp("2006-03-31")
    serie = si.serie_insider(df, pd.Timestamp("2024-01-31"), "AAA")
    assert serie.loc["2024-01-03"] == 1 and serie.loc["2024-01-04"] == 2 and serie.loc["2024-01-31"] == 2
    assert serie.loc["2024-02-01":].empty
    assert si.serie_insider(df, pd.Timestamp("2024-01-31"), "MERCATO").loc["2024-01-04"] == 2


def test_dati_insufficienti_dice_chi_accorcia_la_storia():
    vecchio = pd.Series(1.0, index=pd.bdate_range("2000-01-03", "2005-12-30"))
    nuovo = pd.Series(1.0, index=pd.bdate_range("2010-01-04", "2020-12-31"))
    c = pf.allinea({"AAA": vecchio, "BBB": nuovo})
    s = pf.StrategiaMulti(universo=["AAA", "BBB"], regola="pesi_uguali")
    esito = pf.esamina_multi(c, s)
    assert esito["verdetto"] == "DATI INSUFFICIENTI"
    assert "BBB 2010-01-04" in esito["motivo"] and "AAA 2005-12-30" in esito["motivo"]


def test_scambio_livello_e_collar_con_sola_media():
    idx = pd.bdate_range("2020-01-01", periods=10)
    c = pd.DataFrame({"SPY": 100.0, "^BXM": 50.0, "^VIX": [15, 25, 30, 18, 15, 22, 10, 10, 10, 30]}, index=idx)
    w = pf.scambio_livello(c, segnale="^VIX", soglia=20, sopra="^BXM", sotto="SPY")
    assert w["^BXM"].tolist() == [0, 1, 1, 0, 0, 1, 0, 0, 0, 1] and (w[["SPY", "^BXM"]].sum(axis=1) == 1).all()
    idx = pd.bdate_range("2020-01-01", periods=300)
    c2 = pd.DataFrame({"SPY": np.r_[np.linspace(100, 200, 200), np.linspace(200, 100, 100)], "^CLL": 100.0}, index=idx)
    w2 = pf.regime_macro(c2, rischio="SPY", rifugio="^CLL", media=50, soglia=1.0)
    assert w2.loc[idx[150], "SPY"] == 1 and w2.loc[idx[290], "^CLL"] == 1


def test_ritorno_breve_compra_i_peggiori():
    idx = pd.bdate_range("2020-01-01", periods=30)
    c = pd.DataFrame({"A": np.linspace(100, 130, 30), "B": np.linspace(100, 70, 30), "C": 100.0}, index=idx)
    w = pf.ritorno_breve(c, finestra=5, primi=1, ribilancio=1)
    assert w.iloc[10]["B"] == 1 and w.iloc[10][["A", "C"]].sum() == 0
    assert w.iloc[:5].isna().all().all()


def test_prefestivi_tiene_la_seduta_prima_del_festivo():
    idx = pd.bdate_range("2025-12-15", "2026-01-09").drop([pd.Timestamp("2025-12-25"), pd.Timestamp("2026-01-01")])
    c = pd.DataFrame({"SPY": 100.0}, index=idx)
    w = pf.prefestivi(c, sedute=1)
    tenute = [d for d, v in w["SPY"].items() if v > 0]
    # il segnale della chiusura del 23/12 vale per il 24/12 (vigilia del festivo); idem 30/12 per il 31/12
    assert tenute == [pd.Timestamp("2025-12-23"), pd.Timestamp("2025-12-30")]


def test_deriva_utili_con_fonte_ear():
    idx = pd.bdate_range("2020-01-01", periods=20)
    c = pd.DataFrame({"AAA": 1.0, "BBB": 1.0, "ear:AAA": 3.0, "ear:BBB": -1.0}, index=idx)
    w = pf.deriva_utili(c, primi=1, ribilancio=1, soglia=0.5, fonte="ear")
    assert (w["AAA"] == 1).all() and (w["BBB"] == -1).all()  # il motore toglie i corti senza long_short


def test_serie_ear_mossa_reale_contro_tipica():
    from desk import fonti_quant as fq

    idx = pd.bdate_range("2015-01-01", "2016-12-30")
    prezzi = pd.Series(100.0, index=idx)
    annunci = []
    livello = 100.0
    for k, g in enumerate(pd.date_range("2015-02-01", periods=6, freq="QS-FEB")):
        d = idx[idx.searchsorted(g)]
        livello *= 1.02 if k % 2 == 0 else 0.98  # reazioni tipiche di ±2%
        prezzi[prezzi.index >= d] = livello
        annunci.append((d, "prima"))
    d = idx[idx.searchsorted(pd.Timestamp("2016-11-01"))]
    prezzi[prezzi.index >= d] = livello * 1.10  # reazione di +10%: molto sopra la tipica
    annunci.append((d, "prima"))
    s = fq.serie_ear(prezzi, annunci, sedute=10)
    assert s.loc[d] > 3 and s.iloc[s.index.searchsorted(d) + 10] == 0


def test_insider_opportunisti_toglie_routine_e_chi_non_ha_storia():
    from desk.storici_insider import opportunisti

    righe = []
    for a in (2010, 2011, 2012, 2013):  # R compra ogni marzo: routine
        righe.append((f"{a}-03-10", "AAA", "R", 1.0))
    for a, m in ((2010, 1), (2011, 5), (2012, 9), (2013, 7)):  # O compra ogni anno in mesi diversi: opportunista
        righe.append((f"{a}-{m:02d}-10", "AAA", "O", 1.0))
    righe.append(("2013-07-10", "AAA", "N", 1.0))  # N senza storia: non classificabile
    df = pd.DataFrame(righe, columns=["data", "ticker", "insider", "valore"]).assign(data=lambda d: pd.to_datetime(d["data"]))
    out = opportunisti(df)
    assert list(out["insider"]) == ["O"] and out["data"].iloc[0] == pd.Timestamp("2013-07-10")


def test_insider_grappolo_con_fonte_opportunisti():
    idx = pd.bdate_range("2020-01-01", periods=10)
    c = pd.DataFrame({"AAA": 1.0, "BBB": 1.0, "insideropp:AAA": [0, 1] + [0] * 8, "insideropp:BBB": 0.0}, index=idx)
    w = pf.insider_grappolo(c, minimo=1, tenuta=3, fonte="insideropp")
    assert w["AAA"].iloc[1:4].eq(1).all() and w["AAA"].iloc[4] == 0 and w["BBB"].eq(0).all()


def test_giorni_evento_prende_il_giorno_della_riunione():
    from desk import fonti_quant as fq

    s = fq.serie_riunioni("data,banca\n2020-01-08,FOMC\n2020-01-09,BCE\n", "FOMC", fino=pd.Timestamp("2020-01-20"))
    assert s.loc["2020-01-08"] == 1 and s.sum() == 1
    idx = pd.bdate_range("2020-01-01", "2020-01-20")
    c = pd.DataFrame({"SPY": 1.0, "riunioni:FOMC": s.reindex(idx)}, index=idx)
    w = pf.giorni_evento(c, prima=1, dopo=1)
    tenuti = w["SPY"].shift(1).fillna(0)  # posizione nel giorno = peso del giorno prima
    assert list(tenuti[tenuti > 0].index.strftime("%m-%d")) == ["01-08", "01-09"]
    w2 = pf.giorni_evento(c, prima=2, dopo=0)
    t2 = w2["SPY"].shift(1).fillna(0)
    assert list(t2[t2 > 0].index.strftime("%m-%d")) == ["01-07", "01-08"]


def test_archivio_insider_segue_i_link_della_pagina_sec(tmp_path):
    """Il 13/12 2026q2 e 2026q3 davano HTTPError all'indirizzo fisso: l'archivio prova anche i link della pagina
    della SEC e gli indirizzi di riserva, come `desk vendite-insider`."""
    import io
    import zipfile
    from datetime import date

    from desk import storici_insider as si

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\tISSUERTRADINGSYMBOL\na1\t02-APR-2006\tAAA\n")
        z.writestr("REPORTINGOWNER.tsv", "ACCESSION_NUMBER\tRPTOWNERCIK\na1\t1\n")
        z.writestr("NONDERIV_TRANS.tsv", "ACCESSION_NUMBER\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\n"
                   "a1\tP\t100\t10\n")
    chiesti = []

    def scarica(url):
        chiesti.append(url)
        if url in si.PAGINE:
            return b'<a href="/files/nuovo/2006q1_form345.zip">2006 Q1</a>'
        if url == "https://www.sec.gov/files/nuovo/2006q1_form345.zip":
            return b.getvalue()
        raise OSError("404")

    fatti = si.aggiorna(tmp_path, scarica, oggi=date(2006, 4, 15))
    assert fatti["fatti"] == ["2006q1"] and not fatti["mancanti"]
    assert si.URL.format(anno=2006, trimestre=1) not in chiesti  # il link della pagina viene prima
