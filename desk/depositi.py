"""Depositi SEC del giorno dal feed RSS pubblico di StockTitan (B-247, 23/12/2026).

La SEC risponde 403 alle Actions pubbliche e al container; il feed RSS per titolo di StockTitan invece risponde e
riporta forma, ora e link di ogni deposito poco dopo l'accettazione. Gira nel giro del mattino pubblico su tutti i
simboli USA di `config/simboli_mercato.txt` e scrive `dati/depositi/ultimo.json`: nessuna scelta di titoli qui.

Si tengono solo le forme che possono cambiare il capitale o portare una notizia (prospetti, registrazioni, deleghe,
8-K e 6-K, bilanci); i movimenti dei dirigenti (forme 3, 4, 5, 144) restano fuori. Il testo dei depositi non si legge.
"""
from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

RSS = "https://www.stocktitan.net/rss/sec-filings/{ticker}"
SITO = "https://www.stocktitan.net/"
GIORNI = 14
FORME = re.compile(r"(424B\d|FWP|[SF]-[134](ASR)?|PRER? ?14A|DEF ?14A|8-K|6-K|10-K|10-Q|20-F)(/A)?")
_TITOLO = re.compile(r"^\[([^\]]+)\]\s*(.*)$", re.S)
_USA = re.compile(r"[A-Z]{1,5}")


def _http(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen

    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; lettore RSS)"}), timeout=20) as r:
        return r.read(5_000_000)


def leggi_rss(xml: bytes | str) -> list[dict]:
    fuori = []
    for e in ET.fromstring(xml).iter("item"):
        m = _TITOLO.match((e.findtext("title") or "").strip())
        url = (e.findtext("link") or "").strip()
        try:
            quando = parsedate_to_datetime(e.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if m and url.startswith(SITO):
            fuori.append({"forma": m[1].strip().upper(), "titolo": m[2].strip(), "depositato_utc": quando.isoformat(),
                          "url": url})
    return fuori


def raccogli(config, oggi: date | None = None, *, simboli: list[str] | None = None,
             http: Callable[[str], bytes] = _http, pausa: float = 0.3) -> dict:
    if simboli is None:
        from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli

        simboli = leggi_simboli(config.radice / FILE_SIMBOLI)
    oggi = oggi or date.today()
    inizio = datetime.combine(oggi - timedelta(days=GIORNI), datetime.min.time(), timezone.utc)
    esito: dict = {"data": oggi.isoformat(), "fonte": "feed RSS dei depositi di StockTitan", "giorni": GIORNI,
                   "letti": [], "errori": {}, "depositi": []}
    for t in (s for s in simboli if _USA.fullmatch(s)):
        try:
            voci = leggi_rss(http(RSS.format(ticker=t)))
        except Exception as e:  # noqa: BLE001 - un feed che cade non ferma gli altri
            esito["errori"][t] = f"{type(e).__name__}: {e}"[:200]
            continue
        finally:
            time.sleep(pausa)
        esito["letti"].append(t)
        esito["depositi"] += [{"ticker": t, **v} for v in voci
                              if FORME.fullmatch(v["forma"]) and datetime.fromisoformat(v["depositato_utc"]) >= inizio]
    esito["depositi"].sort(key=lambda d: d["depositato_utc"], reverse=True)
    f = config.cartella_dati / "depositi" / "ultimo.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    if not esito["letti"]:
        raise RuntimeError(f"nessun feed letto ({len(esito['errori'])} errori)")
    return esito
