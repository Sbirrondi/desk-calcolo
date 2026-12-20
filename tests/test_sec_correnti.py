"""B-101: feed EDGAR «latest filings» finto, senza rete."""
import json
from datetime import date, datetime, timezone

import desk.sec_correnti as sc


def voce(forma, nome, cik, accesso, ora, voci=(), ruolo="Filer"):
    righe = "".join(f"&lt;br&gt;Item {v}: Qualcosa" for v in voci)
    return f"""<entry>
<title>{forma} - {nome} ({cik:010d}) ({ruolo})</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/{cik}/{accesso.replace('-', '')}/{accesso}-index.htm"/>
<summary type="html"> &lt;b&gt;Filed:&lt;/b&gt; 2026-12-18 &lt;b&gt;AccNo:&lt;/b&gt; {accesso} &lt;b&gt;Size:&lt;/b&gt; 245 KB{righe}</summary>
<updated>{ora}</updated>
<category scheme="https://www.sec.gov/" label="form type" term="{forma}"/>
</entry>"""


def feed(*voci):
    return ('<?xml version="1.0" encoding="ISO-8859-1" ?><feed xmlns="http://www.w3.org/2005/Atom">'
            "<title>Latest Filings</title>" + "".join(voci) + "</feed>").encode("latin-1")


PAGINE = {
    ("8-K", 0): feed(voce("8-K", "AAA Corp", 1, "0000000001-26-000101", "2026-12-18T16:05:12-05:00", ["2.02", "9.01"]),
                     voce("8-K", "BBB Inc", 2, "0000000002-26-000050", "2026-12-18T16:01:00-05:00", ["5.02"])),
    ("8-K", 100): feed(voce("8-K", "CCC Ltd", 3, "0000000003-26-000010", "2026-12-18T15:30:00-05:00", ["8.01"]),
                       voce("8-K", "AAA Corp", 1, "0000000001-26-000101", "2026-12-18T16:05:12-05:00", ["2.02"])),
    ("8-K", 200): feed(),
    ("6-K", 0): feed(voce("6-K", "DDD NV", 4, "0000000004-26-000007", "2026-12-18T06:30:00-05:00")),
    ("6-K", 100): feed(),
}


def http(url):
    if url == sc.SEC_TICKERS:
        return json.dumps({"0": {"cik_str": 1, "ticker": "AAA"}, "1": {"cik_str": 4, "ticker": "DDD"},
                           "2": {"cik_str": 1, "ticker": "AAA-P"}}).encode()
    for (forma, inizio), corpo in PAGINE.items():
        if url == sc.FEED.format(forma=forma, inizio=inizio):
            return corpo
    raise AssertionError(url)


def test_legge_le_voci_del_feed():
    v = sc.leggi_atom(PAGINE[("8-K", 0)])
    assert v[0]["forma"] == "8-K" and v[0]["cik"] == 1 and v[0]["societa"] == "AAA Corp"
    assert v[0]["accesso"] == "000000000126000101" and v[0]["voci"] == ["2.02", "9.01"]
    assert v[0]["accettato_utc"] == "2026-12-18T21:05:12+00:00"
    assert v[0]["url"].endswith("-index.htm")


def test_tutte_le_pagine_senza_doppioni_e_con_simboli(tmp_path):
    adesso = datetime(2026, 12, 18, 21, 30, tzinfo=timezone.utc)
    assert sc.aggiorna(tmp_path, http, adesso) == 4
    dati = json.loads((tmp_path / sc.CARTELLA / "2026-12-18.json").read_text())
    assert [d["cik"] for d in dati] == [4, 3, 2, 1]                       # per ora di accettazione
    assert dati[-1]["tickers"] == ["AAA", "AAA-P"] and dati[1]["tickers"] == []
    assert sc.aggiorna(tmp_path, http, adesso) == 0                       # la run dopo non ripete


def test_ferma_le_pagine_quando_arriva_al_gia_visto():
    chieste = []

    def conta(url):
        chieste.append(url)
        return http(url)
    sc.raccogli(conta, dopo=datetime(2026, 12, 18, 21, 3, tzinfo=timezone.utc), forme=("8-K",))
    assert chieste == [sc.FEED.format(forma="8-K", inizio=0)]


def test_toglie_i_file_vecchi(tmp_path):
    cartella = tmp_path / "c"
    cartella.mkdir()
    (cartella / "2026-11-01.json").write_text("[]")
    sc.salva(cartella, [], {}, date(2026, 12, 18))
    assert not (cartella / "2026-11-01.json").exists()
