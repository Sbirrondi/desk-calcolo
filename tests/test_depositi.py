"""Depositi del giorno dal feed RSS pubblico (B-247): lettura e raccolta, senza rete."""
import json
from datetime import date
from types import SimpleNamespace

from desk import depositi as dp


def _rss(*voci):
    pezzi = "".join(f"<item><title>{t}</title><link>https://www.stocktitan.net/sec-filings/X/{l}.html</link>"
                    f"<pubDate>{d}</pubDate></item>" for t, l, d in voci)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{pezzi}</channel></rss>'.encode()


def test_leggi_rss_forma_titolo_data_e_link():
    v = dp.leggi_rss(_rss(("[424B5] Acme Corp Prospectus", "a", "Tue, 22 Dec 2026 11:03:40 GMT"),
                          ("senza forma", "b", "Tue, 22 Dec 2026 11:03:40 GMT")))
    assert v == [{"forma": "424B5", "titolo": "Acme Corp Prospectus", "depositato_utc": "2026-12-22T11:03:40+00:00",
                  "url": "https://www.stocktitan.net/sec-filings/X/a.html"}]


def test_leggi_rss_scarta_i_link_fuori_dal_sito():
    xml = _rss(("[8-K] Acme", "a", "Tue, 22 Dec 2026 11:03:40 GMT")).replace(b"www.stocktitan.net", b"altro.example")
    assert dp.leggi_rss(xml) == []


def test_raccogli_tiene_forme_utili_e_recenti_e_segna_gli_errori(tmp_path):
    feed = {"AAA": _rss(("[8-K] A", "1", "Tue, 22 Dec 2026 11:00:00 GMT"), ("[4] A insider", "2", "Tue, 22 Dec 2026 11:00:00 GMT"),
                        ("[424B5] A", "3", "Tue, 01 Dec 2026 11:00:00 GMT")),
            "BBB": _rss()}

    def http(url):
        t = url.rsplit("/", 1)[-1]
        if t not in feed:
            raise OSError("403")
        return feed[t]

    c = SimpleNamespace(cartella_dati=tmp_path)
    e = dp.raccogli(c, date(2026, 12, 23), simboli=["AAA", "BBB", "CCC"], http=http, dormi=lambda s: None)
    assert [(d["ticker"], d["forma"]) for d in e["depositi"]] == [("AAA", "8-K")]
    assert e["letti"] == ["AAA", "BBB"] and list(e["errori"]) == ["CCC"]
    assert json.loads((tmp_path / "depositi" / "ultimo.json").read_text())["data"] == "2026-12-23"


def test_dopo_un_429_aspetta_la_finestra_una_volta_sola(tmp_path):
    from urllib.error import HTTPError

    pause, chiamate = [], []

    def http(url):
        chiamate.append(url)
        if len(chiamate) in (1, 3):
            raise HTTPError(url, 429, "Too Many Requests", {}, None)
        return _rss()

    e = dp.raccogli(SimpleNamespace(cartella_dati=tmp_path), date(2026, 12, 23), simboli=["AAA", "BBB"], http=http,
                    dormi=pause.append)
    assert e["letti"] == ["AAA"] and list(e["errori"]) == ["BBB"]
    assert pause.count(dp.ATTESA) == 1


def test_il_ritmo_sta_sotto_il_limite_dichiarato_dal_feed():
    assert 300 / dp.PAUSA < 30
