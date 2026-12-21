"""B-140. Pressione di copertura dai rapporti COT storici e regola di classifica, dati finti senza rete."""

import io
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import cot_storico as cs
from desk import portafogli as pf

INTESTAZIONE = ('"Market and Exchange Names","As of Date in Form YYYY-MM-DD","CFTC Contract Market Code",'
                '"Open Interest (All)","Noncommercial Positions-Long (All)","Noncommercial Positions-Short (All)",'
                '"Commercial Positions-Long (All)","Commercial Positions-Short (All)"\n')


def _zip(righe: list[str], nome: str = "annual.txt") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(nome, INTESTAZIONE + "".join(righe))
    return buf.getvalue()


def test_legge_le_posizioni_dei_commerciali_dallo_zip():
    dati = _zip(['"GOLD - COMMODITY EXCHANGE INC.",2026-12-15,088691,500000,200000,50000,100000,300000\n',
                 '"ALTRO",2026-12-15,999999,10,1,1,1,1\n'])
    serie = cs.leggi_commerciali(dati, {"088691"})
    assert serie == {"088691": {date(2026, 12, 15): (100000, 300000)}}


def test_archivio_con_un_altro_nome_del_file():
    dati = _zip(['"GOLD",2008-12-16,088691,500000,200000,50000,100000,300000\n'], nome="FUT08.TXT")
    assert cs.leggi_commerciali(dati, {"088691"}) == {"088691": {date(2008, 12, 16): (100000, 300000)}}


def test_il_dato_del_martedi_entra_solo_dal_lunedi_dopo():
    assert cs.disponibile_dal(date(2026, 12, 15)) == date(2026, 12, 21)  # martedì → lunedì dopo il venerdì
    s = cs.serie_pressione({date(2026, 12, 8): (100, 300), date(2026, 12, 15): (300, 100)}, fino=date(2026, 12, 23))
    assert s[pd.Timestamp("2026-12-18")] == pytest.approx(0.5)  # ancora il dato dell'8/12: (300-100)/400
    assert s[pd.Timestamp("2026-12-21")] == pytest.approx(-0.5)
    assert pd.Timestamp("2026-12-15") not in s.index or s[pd.Timestamp("2026-12-15")] == pytest.approx(0.5)
    assert s.index.max() == pd.Timestamp("2026-12-23")
    assert (s.index.day_of_week < 5).all()


def test_nessun_dato_prima_della_pubblicazione():
    s = cs.serie_pressione({date(2026, 12, 15): (1, 3)}, fino=date(2026, 12, 23))
    assert s.index.min() == pd.Timestamp("2026-12-21")


def _universo(n=300):
    giorni = pd.bdate_range("2020-01-01", periods=n)
    dati = {x: 100.0 for x in ["USO", "GLD", "SLV", "UNG"]}
    base = {f"cot:{k}": np.tile([0.1, -0.1], n // 2) for k in ["067651", "088691", "084691", "023651"]}
    # l'ultimo tratto: produttori di oro molto più corti della loro storia (z ~ 3), gas molto più lunghi (z ~ -3)
    base["cot:088691"][-10:] = 0.9
    base["cot:023651"][-10:] = -0.9
    return pd.DataFrame({**dati, **base}, index=giorni)


def test_lunghi_dove_i_produttori_sono_piu_corti_della_loro_storia():
    p = pf.pressione_copertura(_universo(), quanti=1, finestra=100)
    ultimo = p.iloc[-1]
    assert ultimo["GLD"] == pytest.approx(1.0) and ultimo["UNG"] == 0
    assert (p.filter(like="cot:").dropna() == 0).all().all()
    assert p.iloc[:49].isna().all().all()  # serve mezza finestra di storia


def test_con_i_corti_vende_dove_i_produttori_sono_piu_lunghi():
    ultimo = pf.pressione_copertura(_universo(), quanti=1, finestra=100, corti=1).iloc[-1]
    assert ultimo["GLD"] == pytest.approx(0.5) and ultimo["UNG"] == pytest.approx(-0.5)
    assert ultimo.abs().sum() == pytest.approx(1.0)


def test_universo_controllato():
    with pytest.raises(ValueError):
        pf.pressione_copertura(_universo().drop(columns=["cot:023651"]))
    with pytest.raises(ValueError):
        pf.pressione_copertura(_universo(), quanti=3, corti=1)  # 2×3 > 4 mercati
