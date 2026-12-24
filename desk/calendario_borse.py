"""Calendario delle borse del desk (B-189): sedute attese per ciascuna borsa, feste e mezze sedute.

Dati in `config/calendario_borse.yaml` (2026-2027, fonti ufficiali dove leggibili). Fuori dagli anni coperti il
calendario conosce solo i fine settimana e lo dice (`coperto`).
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

FILE = Path(__file__).resolve().parent.parent / "config" / "calendario_borse.yaml"
CRIPTO, CAMBI = "CRIPTO", "CAMBI"


@lru_cache(maxsize=4)
def carica(percorso: str = str(FILE)) -> dict:
    d = yaml.safe_load(Path(percorso).read_text(encoding="utf-8"))
    for b in d["borse"].values():
        b["chiuse"] = {date.fromisoformat(str(x)) for x in b.get("chiuse") or []}
        b["mezze"] = {date.fromisoformat(str(x)) for x in b.get("mezze") or []}
        anni = {x.year for x in b["chiuse"] | b["mezze"]}
        b["anni"] = anni
    return d


def borsa(ticker: str, cal: dict | None = None) -> str:
    cal = cal or carica()
    if ticker.endswith("-USD"):
        return CRIPTO
    if ticker.endswith("=X"):
        return CAMBI
    if ticker in cal.get("indici", {}):
        return cal["indici"][ticker]
    if "." in ticker and not ticker.startswith("^"):
        return cal.get("suffissi", {}).get("." + ticker.rsplit(".", 1)[1], "XNYS")
    return "XNYS"


def aperta(codice: str, g: date, cal: dict | None = None) -> bool:
    if codice == CRIPTO:
        return True
    if g.weekday() >= 5:
        return False
    if codice == CAMBI:
        return True
    cal = cal or carica()
    return g not in cal["borse"][codice]["chiuse"]


def ultima_seduta(codice: str, prima_di: date, cal: dict | None = None) -> date:
    """L'ultima seduta della borsa strettamente prima di `prima_di`."""
    g = prima_di - timedelta(days=1)
    while not aperta(codice, g, cal):
        g -= timedelta(days=1)
    return g


def mezza(codice: str, g: date, cal: dict | None = None) -> bool:
    cal = cal or carica()
    return codice in cal["borse"] and g in cal["borse"][codice]["mezze"]


def coperto(codice: str, g: date, cal: dict | None = None) -> bool:
    cal = cal or carica()
    return codice in (CRIPTO, CAMBI) or g.year in cal["borse"][codice]["anni"]


def wall_street_aperta(adesso: datetime) -> bool:
    """Seduta regolare di New York in corso: 9:30-16:00 ora locale, fino alle 13:00 nelle mezze sedute."""
    ny = adesso.astimezone(ZoneInfo("America/New_York"))
    fine = time(13) if mezza("XNYS", ny.date()) else time(16)
    return aperta("XNYS", ny.date()) and time(9, 30) <= ny.time() < fine
