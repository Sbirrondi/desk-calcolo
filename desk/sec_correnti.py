"""Depositi correnti di tutta la borsa dal feed EDGAR «latest filings» (B-101).

Gira nel repo pubblico `desk-calcolo` ogni 30 minuti in orario USA. Non conosce nessun elenco di titoli: legge
tutti gli 8-K e 6-K accettati dalla SEC (feed Atom `getcurrent`, 100 per pagina) e li salva in
`dati/sec/correnti/AAAA-MM-GG.json` (data di accettazione, ora di New York), una volta sola per numero di accesso,
con i simboli della società presi da `company_tickers.json`. Il desk privato importa il file e filtra su book e
tesi (`desk sveglia-sec --dal-pubblico`): il book non esce mai dal privato.

I file più vecchi di `GIORNI_TENUTI` si cancellano: servono per l'allerta, non come archivio.
"""

from __future__ import annotations

import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

FEED = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={forma}&company=&dateb=&owner=include"
        "&start={inizio}&count=100&output=atom")
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
FORME = ("8-K", "6-K")
PAGINE_MASSIME = 10  # 1.000 depositi per forma: più di quanti ne arrivino in 30 minuti anche in stagione di conti
GIORNI_TENUTI = 14
CARTELLA = Path("dati") / "sec" / "correnti"

_ATOM = "{http://www.w3.org/2005/Atom}"
_TITOLO = re.compile(r"^(?P<forma>[\w/-]+) - (?P<nome>.*) \((?P<cik>\d{1,10})\) \((?P<ruolo>[^)]*)\)\s*$")
_ACCESSO = re.compile(r"AccNo:\s*(?:</b>)?\s*([\d-]{18,20})", re.I)
_VOCE = re.compile(r"Item\s+(\d+\.\d+)", re.I)


# La SEC rifiuta (403) uno User-Agent senza un contatto in forma di email. Nel repo pubblico i log sono pubblici:
# niente email personali, solo l'indirizzo noreply di GitHub del proprietario del repo, già pubblico nei commit.
UA_PREDEFINITO = "desk-calcolo github.com/Sbirrondi/desk-calcolo 268245213+Sbirrondi@users.noreply.github.com"


def http_sec(url: str, limite: int = 20_000_000) -> bytes:  # pragma: no cover - rete
    """GET verso la SEC con lo User-Agent dichiarato (variabile SEC_USER_AGENT) e al massimo 10 richieste al secondo."""
    from urllib.request import Request, urlopen

    ua = os.environ.get("SEC_USER_AGENT") or UA_PREDEFINITO
    with urlopen(Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"}), timeout=20) as r:
        dati = r.read(limite + 1)
    if len(dati) > limite:
        raise ValueError("risposta SEC troppo grande")
    time.sleep(0.15)
    return dati


def leggi_atom(xml: bytes | str) -> list[dict]:
    """Voci del feed: forma, società, CIK, numero di accesso, voci 8-K, ora di accettazione (UTC), link."""
    radice = ET.fromstring(xml)
    fuori = []
    for e in radice.iter(f"{_ATOM}entry"):
        titolo = (e.findtext(f"{_ATOM}title") or "").strip()
        m = _TITOLO.match(titolo)
        if not m:
            continue
        sommario = html.unescape(e.findtext(f"{_ATOM}summary") or "")
        accesso = _ACCESSO.search(sommario)
        quando = e.findtext(f"{_ATOM}updated") or ""
        try:
            ora = datetime.fromisoformat(quando.strip()).astimezone(timezone.utc)
        except ValueError:
            continue
        link = e.find(f"{_ATOM}link")
        fuori.append({"forma": m["forma"], "societa": m["nome"].strip(), "cik": int(m["cik"]),
                      "ruolo": m["ruolo"], "accesso": accesso.group(1).replace("-", "") if accesso else None,
                      "voci": list(dict.fromkeys(_VOCE.findall(sommario))),
                      "accettato_utc": ora.isoformat(), "url": link.get("href") if link is not None else None})
    return [x for x in fuori if x["accesso"]]


def raccogli(http: Callable[[str], bytes], *, dopo: datetime | None = None, forme=FORME,
             pagine: int = PAGINE_MASSIME) -> list[dict]:
    """Tutte le pagine del feed fino al primo deposito non più recente di `dopo` (o alla pagina vuota)."""
    tutti = []
    for forma in forme:
        for p in range(pagine):
            voci = leggi_atom(http(FEED.format(forma=forma, inizio=p * 100)))
            if not voci:
                break
            tutti += voci
            if dopo and min(datetime.fromisoformat(v["accettato_utc"]) for v in voci) <= dopo:
                break
    return tutti


def _giorno_ny(accettato_utc: str) -> str:
    """Giorno di New York (UTC-5; l'ora legale sposta solo i depositi tra le 19 e le 20 di NY, di sera)."""
    return (datetime.fromisoformat(accettato_utc) - timedelta(hours=5)).date().isoformat()


def salva(cartella: Path, depositi: list[dict], simboli: dict[int, list[str]], oggi: date) -> int:
    """Aggiunge i depositi nuovi ai file del giorno; toglie i file vecchi. Restituisce quanti sono nuovi."""
    cartella.mkdir(parents=True, exist_ok=True)
    per_giorno: dict[str, list[dict]] = {}
    for d in depositi:
        per_giorno.setdefault(_giorno_ny(d["accettato_utc"]), []).append(d)
    nuovi = 0
    for giorno, elenco in per_giorno.items():
        f = cartella / f"{giorno}.json"
        vecchi = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
        visti = {(v["accesso"], v["cik"]) for v in vecchi}
        for d in elenco:
            if (d["accesso"], d["cik"]) in visti:
                continue
            visti.add((d["accesso"], d["cik"]))
            vecchi.append({**d, "tickers": simboli.get(d["cik"], [])})
            nuovi += 1
        vecchi.sort(key=lambda v: (v["accettato_utc"], v["accesso"]))
        f.write_text(json.dumps(vecchi, ensure_ascii=False, indent=0), encoding="utf-8")
    limite = (oggi - timedelta(days=GIORNI_TENUTI)).isoformat()
    for f in cartella.glob("*.json"):
        if f.stem < limite:
            f.unlink()
    return nuovi


def simboli_sec(http: Callable[[str], bytes]) -> dict[int, list[str]]:
    mappa: dict[int, list[str]] = {}
    for v in json.loads(http(SEC_TICKERS)).values():
        mappa.setdefault(int(v["cik_str"]), []).append(str(v["ticker"]).upper())
    return mappa


def aggiorna(radice: Path, http: Callable[[str], bytes], adesso: datetime | None = None) -> int:
    adesso = adesso or datetime.now(timezone.utc)
    cartella = radice / CARTELLA
    ultimi = sorted(cartella.glob("*.json"))
    dopo = None
    if ultimi:
        dati = json.loads(ultimi[-1].read_text(encoding="utf-8"))
        if dati:
            dopo = datetime.fromisoformat(dati[-1]["accettato_utc"])
    depositi = raccogli(http, dopo=dopo)
    return salva(cartella, depositi, simboli_sec(http), adesso.date())
