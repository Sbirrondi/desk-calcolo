"""Short interest di tutta la borsa USA dai file gratuiti della FINRA (B-103, parte pubblica).

Gira nel repo pubblico `desk-calcolo` (il container di Claude non raggiunge cdn.finra.org). Non conosce nessun
elenco di titoli: scarica il file intero dell'ultima data di regolamento (`shrtAAAAMMGG.csv`, due al mese, pubblicato
circa 8 giorni lavorativi dopo il 15 e la fine del mese) e lo salva compatto in
`dati/finra/short_interest/AAAA-MM-GG.json` con `ultimo.json` che punta all'ultimo file. Il desk privato lo legge da
raw.githubusercontent.com e filtra i suoi titoli (`desk short-interest`).

Le colonne si riconoscono dal nome (la FINRA le ha cambiate negli anni) e il separatore dalla prima riga.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

URL = "https://cdn.finra.org/equity/otcmarket/biweekly/shrt{giorno}.csv"
CARTELLA = Path("dati") / "finra" / "short_interest"
GIORNI_CERCATI = 40
FILE_TENUTI = 6

COLONNE = {
    "simbolo": ("symbolCode", "issueSymbolIdentifier", "Symbol"),
    "corrente": ("currentShortPositionQuantity", "currentShortShareNumber", "Current Short"),
    "precedente": ("previousShortPositionQuantity", "previousShortShareNumber", "Previous Short"),
    "volume_medio": ("averageDailyVolumeQuantity", "averageShortShareNumber", "Avg Daily Vol"),
    "giorni_copertura": ("daysToCoverQuantity", "daysToCoverNumber", "Days to Cover"),
    "regolamento": ("settlementDate", "Settlement Date"),
}


def _num(x: str | None) -> float | None:
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def leggi(testo: str) -> tuple[str | None, dict[str, list]]:
    """(data di regolamento, {simbolo: [corrente, precedente, volume medio, giorni per coprire]})."""
    righe = testo.splitlines()
    if not righe:
        return None, {}
    sep = "|" if righe[0].count("|") > righe[0].count(",") else ","
    lettore = csv.DictReader(io.StringIO(testo), delimiter=sep)
    campi = {c.strip(): c for c in (lettore.fieldnames or [])}
    mappa = {k: next((campi[n] for n in nomi if n in campi), None) for k, nomi in COLONNE.items()}
    if not mappa["simbolo"] or not mappa["corrente"]:
        raise ValueError(f"colonne FINRA non riconosciute: {list(campi)[:8]}")
    regolamento, uscita = None, {}
    for r in lettore:
        s = (r.get(mappa["simbolo"]) or "").strip().upper()
        cur = _num(r.get(mappa["corrente"]))
        if not s or cur is None:
            continue
        if mappa["regolamento"] and not regolamento:
            regolamento = (r.get(mappa["regolamento"]) or "").strip()[:10] or None
        uscita[s] = [cur] + [_num(r.get(mappa[k])) if mappa[k] else None
                             for k in ("precedente", "volume_medio", "giorni_copertura")]
    return regolamento, uscita


def aggiorna(http: Callable[[str], bytes], oggi: date | None = None, radice: Path = Path(".")) -> Path | None:
    """Cerca all'indietro l'ultimo file pubblicato; se è nuovo lo salva e aggiorna `ultimo.json`."""
    oggi = oggi or date.today()
    cartella = radice / CARTELLA
    for k in range(GIORNI_CERCATI):
        g = oggi - timedelta(days=k)
        if g.weekday() >= 5:
            continue
        try:
            testo = http(URL.format(giorno=g.strftime("%Y%m%d"))).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001  (404/403 per le date senza file)
            continue
        regolamento, dati = leggi(testo)
        if not dati:
            continue
        giorno = regolamento if regolamento and len(regolamento) == 10 and regolamento[4] == "-" else g.isoformat()
        cartella.mkdir(parents=True, exist_ok=True)
        f = cartella / f"{giorno}.json"
        f.write_text(json.dumps({"regolamento": giorno, "file": URL.format(giorno=g.strftime("%Y%m%d")),
                                 "colonne": ["corrente", "precedente", "volume_medio", "giorni_copertura"],
                                 "titoli": dati}, separators=(",", ":")), encoding="utf-8")
        (cartella / "ultimo.json").write_text(json.dumps({"regolamento": giorno, "file": f.name, "titoli": len(dati)}),
                                              encoding="utf-8")
        for vecchio in sorted(cartella.glob("????-??-??.json"))[:-FILE_TENUTI]:
            vecchio.unlink()
        return f
    return None


def http_finra(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "desk-calcolo (github.com/Sbirrondi/desk-calcolo)"}),
                 timeout=60) as r:
        return r.read(60_000_000)
