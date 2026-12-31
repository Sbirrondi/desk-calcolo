"""B-108: guidance numerica dagli allegati 99.1 degli 8-K 2.02 (comunicati finti, niente rete)."""

import json
from datetime import date

import pytest

from desk import guidance as gd

VECCHIO = """<html><body><p>Third quarter revenue was $120.5 million, up 20%.</p>
<p>Business Outlook. For the full year 2026, the Company expects revenue in the range of $480 million to $500 million,
non-GAAP gross margin of 41% to 43% and non-GAAP earnings per share of $1.10 to $1.20.</p></body></html>"""

NUOVO_ALZATA = """<p>Fourth quarter revenue was $140.0 million.</p>
<p>Outlook: For the full year 2026, the Company now expects revenue of $510 million to $530 million, non-GAAP gross
margin of 40% to 42% and non-GAAP earnings per share of $1.10 to $1.20.</p>"""


def test_estrae_ricavi_margine_e_utile_solo_dalle_frasi_di_guidance():
    v = gd.estrai(gd.testo_semplice(VECCHIO))
    assert v["ricavi"]["basso"] == 480e6 and v["ricavi"]["alto"] == 500e6
    assert v["margine_lordo"]["basso"] == 41 and v["margine_lordo"]["alto"] == 43
    assert v["eps"]["basso"] == 1.10 and v["eps"]["alto"] == 1.20 and v["eps"]["non_gaap"]
    assert v["ricavi"]["periodo"] == "full year 2026"
    assert "120.5" not in json.dumps(v)  # il dato del trimestre passato non è guidance


def test_confronto_alzata_abbassata_confermata():
    vecchia = gd.estrai(gd.testo_semplice(VECCHIO))
    nuova = gd.estrai(gd.testo_semplice(NUOVO_ALZATA))
    c = gd.confronta(nuova, vecchia)
    assert c["ricavi"] == "alzata" and c["margine_lordo"] == "abbassata" and c["eps"] == "confermata"


def test_periodo_diverso_non_si_confronta():
    vecchia = gd.estrai(gd.testo_semplice(VECCHIO))
    nuova = gd.estrai("For the first quarter of 2027, we expect revenue between $150 million and $160 million.")
    assert gd.confronta(nuova, vecchia)["ricavi"] == "nuovo periodo"


def test_trova_l_ultimo_8k_202_e_l_allegato_991():
    sub = {"filings": {"recent": {
        "form": ["8-K", "4", "8-K"], "accessionNumber": ["0001-26-000010", "0001-26-000009", "0001-26-000005"],
        "filingDate": ["2026-11-05", "2026-11-04", "2026-10-01"], "items": ["2.02,9.01", "", "5.02"],
        "primaryDocument": ["a.htm", "f4.xml", "b.htm"]}}}
    [d] = gd.otto_k_risultati(sub, date(2026, 12, 20), giorni=120)
    assert d["accesso"] == "000126000010" and d["data"] == "2026-11-05"
    indice = {"directory": {"item": [{"name": "a.htm"}, {"name": "ex99-1.htm"}, {"name": "ex99-2.htm"}]}}
    assert gd.allegato_991(indice) == "ex99-1.htm"


def test_storico_e_markdown(tmp_path):
    vecchia = {"data": "2026-08-05", "voci": gd.estrai(gd.testo_semplice(VECCHIO)), "url": "u1"}
    nuova = {"data": "2026-11-05", "voci": gd.estrai(gd.testo_semplice(NUOVO_ALZATA)), "url": "u2"}
    riga = gd.aggiorna_storico(tmp_path / "ABC.json", "ABC", nuova, precedente=vecchia)
    assert riga["confronto"]["ricavi"] == "alzata"
    md = gd.in_markdown([riga], date(2026, 12, 20))
    assert "ABC" in md and "alzata" in md and "510" in md


# Struttura del comunicato Micron del 17/12/2026 (tabella con ±, colonne GAAP e non GAAP), numeri del comunicato
TABELLA = """<p>Revenue of $63.61 billion versus $54.23 billion for the prior quarter.</p>
<h3>Business Outlook</h3><p>The following table presents Micron's guidance for the second quarter of 2027:</p>
<table><tr><td></td><td>GAAP</td><td>Non-GAAP</td></tr>
<tr><td>Revenue</td><td>$68.0 billion ± $1.5 billion</td><td>$68.0 billion ± $1.5 billion</td></tr>
<tr><td>Gross margin</td><td>87.0% ± 1.0%</td><td>87.0% ± 1.0%</td></tr>
<tr><td>Diluted earnings per share</td><td>$43.15 ± $1.00</td><td>$43.50 ± $1.00</td></tr></table>"""


def test_tabella_con_piu_meno():
    v = gd.estrai(gd.testo_semplice(TABELLA))
    assert v["ricavi"]["basso"] == 66.5e9 and v["ricavi"]["alto"] == 69.5e9
    assert v["margine_lordo"]["basso"] == 86.0 and v["margine_lordo"]["alto"] == 88.0
    assert v["eps"]["basso"] == 42.15 and v["eps"]["alto"] == 44.15 and not v["eps"]["non_gaap"]
    assert v["ricavi"]["periodo"] == "second quarter of 2027"


def test_il_blocco_dell_outlook_non_spezza_la_parola_million():
    testo = "Outlook For the full year 2026, the Company expects revenue in the range of $480 million to $500 million."
    v = gd.estrai(testo)["ricavi"]
    assert (v["basso"], v["alto"]) == (480e6, 500e6)


def test_un_risultato_sopra_la_guida_non_e_una_previsione_e_il_totale_batte_il_settore():
    testo = ("This brought our consolidated revenue to $35.4 billion, up 97% and above our guidance of $34.8 billion. "
             "For Q1, we forecast infrastructure software revenue to be $8.6 billion. "
             "For Q1 2027, we expect consolidated revenue to grow to $38.7 billion.")
    v = gd.estrai(testo)["ricavi"]
    assert v["basso"] == 38.7e9 and v["periodo"] == "q1 2027"


def test_periodi_non_letti_non_fanno_una_guida_alzata():
    a, b = ({"ricavi": {"basso": x, "alto": x, "periodo": None}} for x in (76e9, 64e9))
    assert gd.confronta(a, b) == {"ricavi": "periodo non letto"}
    v = gd.estrai("We share our guidance today. Under our outlook, consolidated revenues were $127.6 billion, up 25%. "
                  "We expect 4th quarter 2026 total revenue to be in the range of $73 to $76 billion.")["ricavi"]
    assert v["alto"] == 76e9 and v["periodo"] == "4th quarter 2026"


def test_piu_o_meno_in_percento_e_in_punti_base():
    v = gd.estrai("For the fourth quarter, revenue is expected to be $130.0 billion, plus or minus 3%. "
                  "For the fourth quarter, GAAP gross margin is expected to be 71.5%, plus or minus 50 basis points.")
    assert (v["ricavi"]["basso"], v["ricavi"]["alto"]) == (pytest.approx(126.1e9), pytest.approx(133.9e9))
    assert (v["margine_lordo"]["basso"], v["margine_lordo"]["alto"]) == (71.0, 72.0)
