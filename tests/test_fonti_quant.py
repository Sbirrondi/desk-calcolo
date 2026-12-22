from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import fonti_quant as fq
from desk import portafogli as pf


def test_fred_spostata_del_ritardo_e_portata_avanti():
    csv = "observation_date,IR3TIB01EZM156N\n2024-01-01,3.9\n2024-02-01,.\n2024-03-01,3.8\n"
    s = fq.serie_fred_da_csv(csv, ritardo_giorni=45, fino=date(2024, 5, 31))
    assert s.index[0] == pd.Timestamp("2024-02-15")  # 1/1 + 45 giorni
    assert s[pd.Timestamp("2024-04-12")] == 3.9  # il dato di marzo vale solo dal 15/4
    assert s[pd.Timestamp("2024-04-15")] == 3.8 and s.index[-1] == pd.Timestamp("2024-05-31")


def _fatto(inizio, fine, val, depositato, form="10-Q"):
    return {"start": inizio, "end": fine, "val": val, "filed": depositato, "form": form}


def _fatti(righe):
    return {"facts": {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": righe}}}}}


def test_eps_trimestrali_point_in_time_e_quarto_trimestre_ricavato():
    righe = [_fatto("2023-01-01", "2023-03-31", 1.0, "2023-05-01"),
             _fatto("2023-01-01", "2023-03-31", 1.1, "2024-05-01"),  # rideposito: vale il primo
             _fatto("2023-04-01", "2023-06-30", 1.2, "2023-08-01"),
             _fatto("2023-07-01", "2023-09-30", 1.3, "2023-11-01"),
             _fatto("2023-01-01", "2023-06-30", 2.2, "2023-08-01"),  # semestre: ignorato
             _fatto("2023-01-01", "2023-12-31", 5.0, "2024-02-20", "10-K")]
    e = fq.eps_trimestrali(_fatti(righe))
    assert list(e["eps"].round(6)) == [1.0, 1.2, 1.3, 1.5]
    assert e["depositato"].iloc[0] == pd.Timestamp("2023-05-01")
    assert e["depositato"].iloc[-1] == pd.Timestamp("2024-02-20")


def _storia(n=16, salto=None):
    fine = pd.date_range("2020-03-31", periods=n, freq="QE")
    eps = 1 + 0.05 * np.arange(n) + np.tile([0, 0.02, -0.01, 0.03], n // 4 + 1)[:n]
    if salto is not None:
        eps[salto] += 1.0
    return pd.DataFrame({"fine": fine, "depositato": fine + pd.Timedelta(days=35), "eps": eps})


def test_sue_usa_solo_il_passato_e_segna_la_sorpresa():
    s = fq.sue(_storia(salto=12))
    grande = s[s["fine"] == _storia()["fine"].iloc[12]]["sue"].iloc[0]
    altri = s[s["fine"] != _storia()["fine"].iloc[12]]["sue"].abs()
    assert grande > 5 * altri.iloc[:3].max()


def test_serie_sue_vale_dal_deposito_per_poche_sedute():
    st = _storia(salto=12)
    serie = fq.serie_sue(st, fino=date(2024, 12, 31), sedute=10)
    dep = st["depositato"].iloc[12]
    dopo = serie[serie.index >= dep]
    assert dopo.iloc[0] > 1 and (dopo.iloc[10:20] != dopo.iloc[0]).all()
    assert serie[serie.index < dep].iloc[-1] != dopo.iloc[0]
    assert serie.index[0] <= pd.Timestamp("2009-06-01") and serie.iloc[0] == 0


def test_carry_compra_il_tasso_alto_e_incassa_il_differenziale():
    idx = pd.bdate_range("2020-01-01", periods=300)
    c = pd.DataFrame({"ALTO": 1.0, "BASSO": 1.0, "MEDIO": 1.0, "fred:A": 5.0, "fred:B": 0.0, "fred:M": 2.0,
                      "fred:USD": 2.0}, index=idx)
    s = pf.StrategiaMulti(universo=list(c.columns), regola="carry", direzione="long_short", costi_bps=0,
                          tassi={"ALTO": ["fred:A", "fred:USD"], "BASSO": ["fred:B", "fred:USD"],
                                 "MEDIO": ["fred:M", "fred:USD"]})
    r, _, pos = pf.rendimenti_multi(c, s, {"primi": 1, "ribilancio": 1})
    # lordo 2 riportato a 1 (leva massima 1): metà lungo, metà corto
    assert pos["ALTO"].iloc[-1] == 0.5 and pos["BASSO"].iloc[-1] == -0.5 and pos["MEDIO"].iloc[-1] == 0
    # lungo +3% e corto su -2%, a metà capitale ciascuno: 2,5% annuo di carry a prezzi fermi
    assert r.iloc[-1] == pytest.approx(0.025 / 252)
    with pytest.raises(ValueError):
        pf.StrategiaMulti(universo=["ALTO"], regola="carry", tassi={"ALTO": ["fred:A", "fred:USD"]})


def test_deriva_utili_compra_le_sorprese_positive():
    idx = pd.bdate_range("2020-01-01", periods=50)
    c = pd.DataFrame({"X": 10.0, "Y": 10.0, "Z": 10.0, "sue:X": 3.0, "sue:Y": -2.0, "sue:Z": 0.0}, index=idx)
    p = pf.deriva_utili(c, primi=1, ribilancio=1)
    assert (p["X"] == 1).all() and (p["Y"] == -1).all() and (p[["Z", "sue:X"]] == 0).all().all()
    lungo = pf.StrategiaMulti(universo=list(c.columns), regola="deriva_utili")
    _, _, pos = pf.rendimenti_multi(c, lungo, {"primi": 1, "ribilancio": 1})
    assert pos["X"].iloc[-1] == 1 and pos["Y"].iloc[-1] == 0 and pos["sue:X"].abs().max() == 0


def test_etichette_diverse_negli_anni_si_uniscono():
    f = {"facts": {"us-gaap": {
        "EarningsPerShareBasicAndDiluted": {"units": {"USD/shares": [_fatto("2015-01-01", "2015-03-31", 0.5,
                                                                            "2015-05-01")]}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": [_fatto("2020-01-01", "2020-03-31", 0.9,
                                                                    "2020-05-01")]}}}}}
    assert list(fq.eps_trimestrali(f)["eps"]) == [0.5, 0.9]


def test_ritardo_fred_secondo_la_frequenza():
    giornaliera = pd.bdate_range("2024-01-01", periods=30)
    settimanale = pd.date_range("2024-01-05", periods=30, freq="W-FRI")
    mensile = pd.date_range("2024-01-01", periods=12, freq="MS")
    assert fq.ritardo_per(giornaliera) == 2
    assert fq.ritardo_per(settimanale) == 7
    assert fq.ritardo_per(mensile) == fq.RITARDO_FRED_GIORNI
    csv = "observation_date,NFCI\n" + "\n".join(f"{d.date()},{i}" for i, d in enumerate(settimanale))
    s = fq.serie_fred_da_csv(csv, fino=date(2024, 8, 30))
    assert s.index[0] == pd.Timestamp("2024-01-12")  # venerdì 5/1 + 7 giorni


def test_indice_cboe_da_csv():
    s = fq.serie_indice_cboe("DATE,OPEN,HIGH,LOW,CLOSE\n06/30/1986,100,100,100,100\n07/01/1986,100,101,99,100.5\n")
    assert s.index[0] == pd.Timestamp("1986-06-30") and s.iloc[-1] == 100.5
    s2 = fq.serie_indice_cboe("DATE,CLL\n2020-01-02,1500\n2020-01-03,1495\n")
    assert s2.iloc[-1] == 1495


def test_indici_costruiti_dopo_i_fatti_valgono_solo_da_quando_si_pubblicano():
    """NFCI (Chicago Fed, online dal 13/4/2011) e STLFSI (St. Louis Fed, prima versione il 5/3/2010) hanno una storia
    ricostruita all'indietro: prima della pubblicazione nessuno poteva usarli. Il 22/12 il regime macro doveva la
    promozione al 2007-2011, quando questi indici non esistevano."""
    giorni = pd.bdate_range("2007-01-01", "2012-12-31")
    s = pd.Series(1.0, index=giorni)
    nfci = fq.in_tempo_reale("NFCI", s)
    assert nfci.index[0] >= pd.Timestamp("2011-04-13") and nfci.index[-1] == giorni[-1]
    assert fq.in_tempo_reale("STLFSI4", s).index[0] >= pd.Timestamp("2010-03-05")
    assert fq.in_tempo_reale("DTB3", s).index[0] == giorni[0]  # tassi di mercato: noti il giorno stesso
    assert fq.in_tempo_reale("NFCI@7", s).index[0] >= pd.Timestamp("2011-04-13")
