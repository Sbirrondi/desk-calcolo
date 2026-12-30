"""Setaccio notturno (B-319): dati finti, niente rete."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from desk import setaccio as s

OGGI = date(2026, 12, 29)  # martedì
CAMBI = {"EUR": 1.0, "USD": 0.9, "GBP": 1.2, "SEK": 0.09}


def quota(sim, nome, regione="us", **k):
    return {"symbol": sim, "longName": nome, "quoteType": "EQUITY", "currency": "USD", "financialCurrency": "USD", "marketCap": 1e9,
            "regularMarketPrice": 10.0, "averageDailyVolume3Month": 1e6, "_regione": regione, "_settore": "Technology"} | k


def test_universo_penny_di_londra_e_cambi():
    uni, _ = s.universo([quota("ABC.L", "Abc PLC", "gb", currency="GBp", financialCurrency="GBP", regularMarketPrice=500.0,
                               averageDailyVolume3Month=1e5)], CAMBI)
    assert uni[0]["valuta"] == "GBP"
    assert uni[0]["scambi_eur"] == pytest.approx(1e5 * 5 * 1.2)   # 500 penny = 5 sterline
    assert uni[0]["cap_eur"] == pytest.approx(1.2e9)


def test_universo_tiene_la_quotazione_piu_scambiata():
    uni, scarti = s.universo([quota("APC.DE", "Apple Inc.", "de", currency="EUR", averageDailyVolume3Month=3e4), quota("AAPL", "Apple Inc.")], CAMBI)
    assert [r["ticker"] for r in uni] == ["AAPL"]
    assert scarti["seconda quotazione della stessa società"] == 1


def test_universo_scarta_e_dice_perche():
    uni, scarti = s.universo([quota("A", "Piccola", marketCap=2e7), quota("B", "Ferma", averageDailyVolume3Month=10),
                              quota("C", "Centesimi", regularMarketPrice=0.5), quota("D", "Senza cambio", currency="XXX"),
                              quota("TOM.DE", "Toyota", "de", currency="EUR", financialCurrency="JPY")], CAMBI)
    assert uni == [] and sum(scarti.values()) == 5 and len(scarti) == 5


def bilancio(**k):
    due = lambda a, b: {"2025-12-31": a, "2024-12-31": b}  # noqa: E731
    b = {"annualTotalAssets": due(1000, 800), "annualCashCashEquivalentsAndShortTermInvestments": due(100, 50), "annualTotalDebt": due(200, 150),
         "annualStockholdersEquity": due(500, 400), "annualTotalRevenue": due(900, 700), "annualOperatingIncome": due(100, 80),
         "annualReconciledDepreciation": due(40, 30), "annualAccountsReceivable": due(120, 100), "annualInventory": due(60, 50),
         "annualAccountsPayable": due(70, 60), "annualNetIncome": due(80, 60), "annualOperatingCashFlow": due(110, 60),
         "annualFreeCashFlow": due(50, 20), "annualFinancingCashFlow": due(10, 10), "annualNetIssuancePaymentsOfDebt": due(50, 0),
         "annualNetCommonStockIssuance": due(-20, 0), "quarterlyNetIncome": {"2026-09-30": 30, "2025-09-30": 20},
         "quarterlyTotalAssets": {"2026-09-30": 1000, "2025-09-30": 800}, "quarterlyStockholdersEquity": {"2026-09-30": 600}}
    return b | k


def test_misure_a_mano():
    m, avvisi = s.misure(bilancio(), 1000.0, 0.5, OGGI)
    assert avvisi == []
    assert m["noa_at"] == pytest.approx(600 / 800)
    assert m["noa_gr1a"] == pytest.approx((600 - 500) / 1000)
    assert m["sale_bev"] == pytest.approx(900 / 600)
    assert m["eqnetis_at"] == pytest.approx(-0.02) and m["netis_at"] == pytest.approx(0.03)
    assert m["cop_at"] == pytest.approx((100 + 40 - (110 - 90)) / 1000)
    assert m["oaccruals_at"] == pytest.approx(-0.03)
    assert m["ocf_at_chg1"] == pytest.approx(0.11 - 0.075)
    assert m["fcf_me"] == pytest.approx(50 * 0.5 / 1000)
    assert m["niq_be"] == pytest.approx(0.05) and m["niq_at_chg1"] == pytest.approx(0.03 - 0.025)


def test_misure_mancanti_non_diventano_zero():
    b = bilancio()
    for k in ("annualAccountsReceivable", "annualFinancingCashFlow", "quarterlyNetIncome", "annualStockholdersEquity"):
        b.pop(k)
    m, _ = s.misure(b, 1000.0, None, OGGI)
    assert not {"cop_at", "netis_at", "eqnetis_at", "niq_be", "niq_at_chg1", "noa_at", "fcf_me"} & set(m)


def test_bilancio_vecchio_e_attivo_triplicato():
    assert s.misure({"annualTotalAssets": {"2024-06-30": 5}}, 1.0, 1.0, OGGI) == ({}, ["bilancio vecchio"])
    _, avvisi = s.misure(bilancio(annualTotalAssets={"2025-12-31": 4000, "2024-12-31": 800}), 1.0, 1.0, OGGI)
    assert avvisi == ["attivo cambiato di oltre tre volte"]


def serie(n=300, passo=0.001, rumore=0.02, fine="2026-12-28"):
    r = np.random.default_rng(1).normal(passo, rumore, n)
    return pd.Series(100 * np.cumprod(1 + r), index=pd.bdate_range(end=fine, periods=n))


def test_momento_salta_l_ultimo_mese_e_offerta():
    x = serie()
    m, avvisi = s.misure_prezzo(x, OGGI)
    assert m["ret_12_1"] == pytest.approx(x.iloc[-22] / x.iloc[-253] - 1) and avvisi == []
    assert "offerta" in s.misure_prezzo(serie(rumore=0.001), OGGI)[1][0]
    assert s.misure_prezzo(serie(fine="2026-12-01"), OGGI) == ({}, ["prezzo vecchio"])


def righe(n=200, area="Europa", settore="Technology", cap=1e8):
    g = np.random.default_rng(3)
    out = []
    for i in range(n):
        q = i / n   # i alto = migliore su tutto
        out.append({"ticker": f"{area[0]}{settore[0]}{i:03d}", "nome": f"N{i}", "area": area, "settore": settore if i % 3 else "Energy" if settore == "Technology" else settore,
                    "valuta": "EUR", "prezzo": 10.0, "cap_eur": cap, "scambi_eur": 1e6, "avvisi": ""}
                   | {k: segno * (q + g.normal(0, 0.01)) for k, segno in s.SEGNI.items()})
    return out


def test_classifica_rispetta_i_segni():
    d = s.classifica(righe())
    assert d["voto"].iloc[0] == 1.0 and int(d["ticker"].iloc[0][2:]) >= 190
    assert int(d["ticker"].iloc[-1][2:]) < 10


def test_classifica_pochi_pilastri_niente_voto():
    r = righe(50)
    for k in ("ret_12_1", "fcf_me"):   # quattro pilastri su sei
        r[49].pop(k)
    d = s.classifica(r).set_index("ticker")
    assert np.isnan(d.loc[r[49]["ticker"], "voto"]) and d["voto"].notna().sum() == 49


def test_regole_usa_ignorano_il_momento():
    r = righe(60, area="USA")
    a = s.classifica(r).set_index("ticker")["voto"]
    for x in r:
        x["ret_12_1"] = -x["ret_12_1"]
    assert a.equals(s.classifica(r).set_index("ticker")["voto"])


def test_scelta_quote_settori_riposo_e_avvisi():
    d = s.classifica(righe() + righe(area="USA") + righe(area="USA", cap=5e9) + righe(settore="Financial Services"))
    d["ticker"] = d["ticker"] + d["gruppo"].str[-3:]
    primo = s.scegli(d, [], OGGI)
    assert [c["gruppo"] for c in primo].count("Europa piccole") == 2
    assert max(pd.Series([c["settore"] for c in primo]).value_counts()) <= s.MAX_SETTORE
    assert not any("finanziari" in c["gruppo"] for c in primo)
    assert all(c["voto"] > s.QUOTA_ALTA for c in primo)
    assert not {c["ticker"] for c in s.scegli(d, primo, OGGI)} & {c["ticker"] for c in primo}
    assert any("finanziari" in c["gruppo"] for c in s.scegli(d, [], date(2026, 12, 28)))
    d["avvisi"] = "bilancio vecchio"
    assert s.scegli(d, [], OGGI) == []


def prezzi_finti(ticker, crescita, n=80):
    g = pd.bdate_range("2026-12-01", periods=n)
    return pd.DataFrame({t: 100 * (1 + c) ** np.arange(n) for t, c in zip(ticker, crescita)}, index=g)


def test_esiti_coorte_contro_il_gruppo_e_mai_ricalcolati():
    c = s.classifica(righe(100))
    p = prezzi_finti(c["ticker"], c["voto"] / 1000)
    e = s.aggiorna_esiti({}, {"2026-12-04": c}, [], p)
    assert set(e["coorti"]) == {"2026-12-04|21", "2026-12-04|63"}
    x = e["coorti"]["2026-12-04|21"]["Europa piccole"]
    assert x["alto"] > 0 > x["basso"] and x["correlazione"] == 1.0 and x["spariti"] == 0
    assert s.aggiorna_esiti(e, {"2026-12-04": c}, [], p * 0 + 1) == e


def test_esiti_partono_dalla_chiusura_dopo_e_contano_gli_spariti():
    p = prezzi_finti(["A"], [0.01])
    dopo = p["A"][p.index > "2026-12-04"]
    assert s.rendimento(p["A"], date(2026, 12, 4), 21) == pytest.approx(dopo.iloc[21] / dopo.iloc[0] - 1)
    c = s.classifica(righe(100))
    p = prezzi_finti(c["ticker"], c["voto"] / 1000).drop(columns=list(c["ticker"][:7]))
    assert s.aggiorna_esiti({}, {"2026-12-04": c}, [], p)["coorti"]["2026-12-04|21"]["Europa piccole"]["spariti"] == 7


def test_esito_di_una_consegna():
    c = s.classifica(righe(100))
    p = prezzi_finti(c["ticker"], c["voto"] / 1000)
    x = {"ticker": c["ticker"][0], "gruppo": "Europa piccole", "data": "2026-12-07"}
    e = s.aggiorna_esiti({}, {"2026-12-04": c}, [x], p)["consegne"]
    v = e[f"2026-12-07|{x['ticker']}|21"]
    assert v["eccesso"] > 0 and v["eccesso"] == pytest.approx(v["rendimento"] - v["gruppo"], abs=0.02)


def test_leggi_bilancio():
    b = s.leggi_bilancio({"timeseries": {"result": [
        {"meta": {"type": ["annualTotalAssets"]}, "annualTotalAssets": [None, {"asOfDate": "2025-12-31", "currencyCode": "EUR", "reportedValue": {"raw": 5.0}}]},
        {"meta": {"type": ["annualInventory"]}}]}})
    assert b == {"annualTotalAssets": {"2025-12-31": 5.0}, "valuta": "EUR"}


def test_da_rileggere_prima_chi_manca_poi_chi_ha_pubblicato():
    uni = [{"ticker": "FRESCO"}, {"ticker": "VECCHIO"}, {"ticker": "CONTI", "conti": "2026-12-20"}, {"ticker": "NUOVO"},
           {"ticker": "APPENA", "conti": "2026-12-28"}, {"ticker": "FUTURO", "conti": "2027-01-20"}]
    arch = {"FRESCO": "2026-12-20", "VECCHIO": "2026-12-01", "CONTI": "2026-12-24", "APPENA": "2026-12-28", "FUTURO": "2026-12-20"}
    assert s.da_rileggere(uni, {k: {"letto": v, "tipi": len(s.TIPI), "voci": {}} for k, v in arch.items()}, OGGI) == ["NUOVO", "CONTI", "VECCHIO"]
    assert s.da_rileggere(uni[:1], {uni[0]["ticker"]: {"letto": OGGI.isoformat(), "voci": {}}}, OGGI) == [uni[0]["ticker"]]  # mancano le voci nuove


def test_europea_vince_se_scambia_almeno_un_decimo_di_new_york():
    uni, _ = s.universo([quota("ASML", "ASML Holding N.V."), quota("ASML.AS", "ASML Holding N.V.", "nl", currency="EUR", averageDailyVolume3Month=2e5)], CAMBI)
    assert [r["ticker"] for r in uni] == ["ASML.AS"]


def test_utile_di_riserva():
    assert s.misure(bilancio(quarterlyNetIncome={}), 1.0, 1.0, OGGI)[0]["niq_be"] == pytest.approx(80 / 4 / 500)


@pytest.mark.parametrize("voci, atteso", [
    ({"annualGrossProfit": {"2025-12-31": 200}, "annualCostOfRevenue": {"2025-12-31": 400}, "annualOperatingRevenue": {"2025-12-31": 1500}}, 1.0),
    ({"annualTotalRevenue": {"2024-12-31": 500}, "annualOperatingRevenue": {"2024-12-31": 505, "2025-12-31": 600}}, 1.0),
    ({"annualTotalRevenue": {"2024-12-31": 500}, "annualOperatingRevenue": {"2024-12-31": 1250, "2025-12-31": 1500}}, None),
    ({"annualOperatingRevenue": {"2025-12-31": 600}}, None),
])
def test_ricavi_operativi_solo_se_confermati(voci, atteso):
    m, _ = s.misure(bilancio(**{"annualTotalRevenue": {}} | voci), 1.0, 1.0, OGGI)
    assert m.get("sale_bev") == (pytest.approx(atteso) if atteso else None)


def test_una_voce_sparita_dalla_fonte_si_vede():
    r = righe(60, area="USA")
    assert s.copertura(s.classifica(r))[1] == []
    for x in r:
        x.pop("sale_bev")
    assert s.copertura(s.classifica(r))[1] == ["USA piccole: sale_bev"]


def test_fondi_chiusi_fuori_ma_non_le_banche():
    fin = {"_settore": "Financial Services"}
    eu = {"currency": "GBp", "regularMarketPrice": 900.0}
    uni, scarti = s.universo([quota("SMT.L", "Scottish Mortgage Investment Trust PLC", "gb", **fin, **eu), quota("NTRS", "Northern Trust Corporation", **fin),
                              quota("GAB", "The Gabelli Equity Trust Fund", **fin), quota("LAND.L", "Land Trust PLC", "gb", _settore="Real Estate", **eu)], CAMBI)
    assert [r["ticker"] for r in uni] == ["LAND.L", "NTRS"] and scarti == {"fondi chiusi quotati": 2}


def _serie(ultimo_anno, n=1200):
    return pd.Series([80.0] * (n - 252) + [ultimo_anno] * 252, index=pd.bdate_range(end=OGGI, periods=n))


def test_avviso_materia_prima_sopra_la_media():
    p = pd.DataFrame({"BZ=F": _serie(100.0), "GC=F": _serie(60.0), "HG=F": _serie(100.0).where(lambda x: x.index > x.index[600])})
    q = s.scarti_materie(p, OGGI)
    assert set(q) == {"petrolio", "oro"}                                 # il rame ha poca storia
    assert q["petrolio"] == pytest.approx(100 / 84.2 - 1, abs=1e-3)
    assert s.avviso_materia("Oil & Gas E&P", q) == "petrolio +19%"
    assert [s.avviso_materia(i, q) for i in ("Gold", "Copper", "Software - Application", None)] == [""] * 4
    assert s.scarti_materie(p, OGGI + pd.Timedelta(days=30)) == {}       # prezzi fermi


def test_avviso_non_cambia_voto_ne_scelta_e_si_misura():
    r = righe(60, area="USA")
    senza, con = s.classifica(r), s.classifica([x | {"materia": "petrolio +19%"} for x in r])
    assert list(senza["voto"]) == list(con["voto"])
    a, b = s.scegli(senza, [], OGGI), s.scegli(con, [], OGGI)
    assert a and [x["ticker"] for x in a] == [x["ticker"] for x in b]
    assert b[0]["materia"] == "petrolio +19%" and "materia" not in a[0]
    c = con.assign(materia=["petrolio +19%"] * 2 + [None] * 58)
    giorni = pd.bdate_range(OGGI, periods=30)
    prezzi = pd.DataFrame({t: [100.0 * (1 + 0.001 * i) ** k for k in range(30)] for i, t in enumerate(c["ticker"])}, index=giorni)
    e = s.esito_coorte(c, prezzi, OGGI, 21)["USA piccole"]
    m = e["avvisi"]["materia"]
    assert m["con"]["titoli"] == 2 and m["senza"]["titoli"] == 4 and e["avvisi"]["almeno_uno"] == m
    assert e["alto"] == pytest.approx((2 * m["con"]["alto"] + 4 * m["senza"]["alto"]) / 6, abs=0.02)


@pytest.mark.parametrize("voci, atteso", [
    ({"quarterlyOperatingIncome": {"2026-09-30": 19.9}, "quarterlyOperatingCashFlow": {"2026-09-30": -9.5}}, "ultimo trimestre"),   # AnaptysBio
    ({"quarterlyOperatingIncome": {"2026-09-30": -5}, "quarterlyOperatingCashFlow": {"2026-09-30": 9}}, ""),                       # il caso opposto no
    ({"trailingOperatingIncome": {"2026-06-30": 5}, "trailingOperatingCashFlow": {"2026-06-30": -1}}, "dodici mesi"),               # conti semestrali
    ({"quarterlyOperatingIncome": {"2026-09-30": 5}, "quarterlyOperatingCashFlow": {"2026-03-31": -1}}, ""),                       # date diverse
    ({"quarterlyOperatingIncome": {"2025-09-30": 5}, "quarterlyOperatingCashFlow": {"2025-09-30": -1}}, ""),                       # vecchi
])
def test_avviso_cassa_opposta(voci, atteso):
    assert s.avviso_cassa(voci, OGGI) == atteso


@pytest.mark.parametrize("voci, atteso", [
    ({"trailingPretaxIncome": {"2026-06-30": 322.6}, "trailingOtherIncomeExpense": {"2026-06-30": 133.2},
      "trailingNetIncome": {"2026-06-30": 281.8}, "trailingNormalizedIncome": {"2026-06-30": 281.8}}, "41% dell'utile"),            # Blue Bird
    ({"annualNetIncome": {"2025-12-31": 100}, "annualNormalizedIncome": {"2025-12-31": 60}}, "40% dell'utile"),                      # Europa
    ({"trailingNetIncome": {"2026-06-30": 100}, "trailingNormalizedIncome": {"2026-06-30": 90}}, ""),
    ({"trailingNetIncome": {"2026-06-30": 100}, "trailingNormalizedIncome": {"2026-06-30": -50}}, "tutto l'utile"),
    ({"trailingNetIncome": {"2026-06-30": -100}, "trailingNormalizedIncome": {"2026-06-30": -300}}, ""),                             # in perdita
    ({}, ""),
])
def test_avviso_voci_fuori_gestione(voci, atteso):
    assert s.avviso_straordinari(voci, OGGI) == atteso


def test_segnali_non_per_i_finanziari():
    b = {"quarterlyOperatingIncome": {"2026-09-30": 5}, "quarterlyOperatingCashFlow": {"2026-09-30": -1}}
    assert s.segnali({"settore": "Healthcare"}, b, None, {}, OGGI) == {"materia": "", "cassa_opposta": "ultimo trimestre", "straordinari": ""}
    assert not any(s.segnali({"settore": "Financial Services"}, b, None, {}, OGGI).values())
    assert len(s.TIPI) == len(set(s.TIPI))


@pytest.mark.parametrize("ora, atteso", [("2026-12-28T23:47", "2026-12-28"), ("2026-12-29T04:58", "2026-12-28"), ("2027-01-02T08:40", "2027-01-01")])
def test_la_corsa_in_ritardo_porta_la_data_della_seduta(ora, atteso):
    assert s.seduta(datetime.fromisoformat(ora + "+00:00")).isoformat() == atteso
