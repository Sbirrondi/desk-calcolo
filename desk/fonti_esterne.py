"""Regime pubblico e indicatori macro facoltativi, senza dati successivi al pacchetto."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
from datetime import date, datetime, timezone
from pathlib import Path
from http.client import HTTPException
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

COCKPIT = "https://raw.githubusercontent.com/Sbirrondi/market-regime-cockpit/main/out/payload.json"
_ARCHIVIO = "https://api.github.com/repos/Sbirrondi/market-data-archive/releases"
_ERRORI = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, OverflowError)


def _scarica(url: str, limite: int, token: str = "", *, binario: bool = False, attesa: float | None = None) -> bytes:
    richiesta = Request(url, headers={
        "Accept": "application/octet-stream" if binario else "application/json",
        "User-Agent": "ai-desk",
    })
    if token:
        # GitHub reindirizza lo scaricamento degli asset su un altro host.
        richiesta.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(richiesta, timeout=attesa or (20 if binario else 5)) as risposta:
        dati = risposta.read(limite + 1)
    if len(dati) > limite:
        raise ValueError("risposta esterna troppo grande")
    return dati


def _numero(valore) -> float:
    if type(valore) not in (int, float) or not math.isfinite(valore):
        raise ValueError("numero non valido")
    return float(valore)


def _adesso() -> datetime:
    return datetime.now(timezone.utc)


# Sedute di storia tenute nella copia del mattino: al backtest serve solo il venerdì precedente,
# il resto (strategia, mercati, 30 anni di storia) pesa ~200 KB al giorno nel repository.
STORIA_ARCHIVIATA = 60


def _archivia(payload: dict, oggi: date, ora: datetime, cartella: Path) -> None:
    """Un solo payload per mattina. Una ripetizione, anche manuale, non cambia il passato."""
    if ora.date() != oggi or not isinstance(payload.get("storia"), list):
        return
    ultimo = date.fromisoformat(payload["meta"]["ultimo_dato"])
    if ultimo > oggi:
        return
    snello = {"meta": payload["meta"], "snapshot": payload.get("snapshot"),
              "storia": payload["storia"][-STORIA_ARCHIVIATA:]}
    copia = json.dumps({"ricevuto_utc": ora.isoformat(), "payload": snello},
                       ensure_ascii=False, allow_nan=False)
    cartella.mkdir(parents=True, exist_ok=True)
    try:
        with (cartella / f"{oggi}.json").open("x", encoding="utf-8") as file:
            file.write(copia + "\n")
    except FileExistsError:
        pass


def _storia(payload: dict, cartella_dati: Path) -> None:
    """La storia dal 1996 per l'Hub (B-284). Se il cockpit cambia formato resta la copia di ieri, e il regime si legge lo stesso."""
    try:
        from . import storia_regime

        storia_regime.salva(payload, cartella_dati)
    except (*_ERRORI, ImportError, IndexError, StopIteration, ArithmeticError):
        pass


def regime(oggi: date, eta_massima: int, *, archivio: Path | None = None) -> dict:
    risultato = {"disponibile": False, "fonte": COCKPIT, "data": None, "eta_giorni": None}
    try:
        payload = json.loads(_scarica(COCKPIT, 2_000_000))
        ricevuto = _adesso()
        snapshot = payload["snapshot"]
        giorno = date.fromisoformat(snapshot["data"])
        eta = (oggi - giorno).days
        risultato.update(data=giorno.isoformat(), eta_giorni=eta)
        if eta < 0 or eta > eta_massima:
            return {**risultato, "motivo": "data futura" if eta < 0 else "dato scaduto"}
        tattico = snapshot["tattico"]
        nome = tattico["stato"]
        strategia = payload["strategia"]["oggi"]
        if not isinstance(nome, str) or not nome.strip() or strategia.get("stato", nome) != nome:
            raise ValueError("regime incoerente")
        esposizione = _numero(strategia["esposizione_%"])
        volatilita = _numero(strategia["vol_attesa_%"])
        if volatilita < 0 or esposizione < 0:
            raise ValueError("valori negativi")
        punteggio = _numero(tattico["punteggio"])
        if archivio is not None:
            _archivia(payload, oggi, ricevuto, archivio)
            _storia(payload, archivio.parent)
        return {**risultato, "disponibile": True, "nome": nome,
                "punteggio": punteggio,
                "esposizione_pct": esposizione, "vol_attesa_pct": volatilita}
    except _ERRORI:
        return {**risultato, "motivo": "cockpit assente o non leggibile"}


def _csv(archivio: ZipFile, percorso: str):
    info = archivio.getinfo(percorso)
    if info.file_size > 64_000_000:
        raise ValueError("serie troppo grande")
    with archivio.open(info) as file:
        yield from csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig"))


def _ultimo_valore(archivio: ZipFile, codice: str, oggi: date) -> dict | None:
    # I CSV serie/ riportano la revisione più recente anche per il passato.
    # In vintage/ scegliamo prima il periodo, poi la revisione nota alla data.
    limite = oggi.isoformat()
    ultima = None
    for riga in _csv(archivio, f"vintage/{codice}.csv"):
        chiave = (riga["periodo"], riga["noto_dal"])
        if not all(chiave) or max(chiave) > limite:
            continue
        if ultima is None or chiave > (ultima["periodo"], ultima["noto_dal"]):
            ultima = riga
    if ultima is None:
        return None
    nota = date.fromisoformat(ultima["noto_dal"])
    return {"periodo": date.fromisoformat(ultima["periodo"]).isoformat(),
            "valore": _numero(float(ultima["valore"])), "noto_dal": nota.isoformat(),
            "eta_giorni": (oggi - nota).days, "qualita": ultima["qualita"], "fonte": ultima["fonte"]}


def _indicatori(dati: bytes, oggi: date) -> dict:
    serie, mancanti = {}, []
    with ZipFile(io.BytesIO(dati)) as archivio:
        for voce in _csv(archivio, "catalogo.csv"):
            if not voce["N."].startswith("M"):
                continue
            codice = voce["id"]
            try:
                valore = _ultimo_valore(archivio, codice, oggi)
            except (KeyError, ValueError, TypeError, csv.Error, BadZipFile):
                valore = None
            if valore is None:
                mancanti.append(codice)
            else:
                serie[codice] = {**valore, "unita": voce["Unità"]}
    return {"disponibile": bool(serie), "serie": serie, "mancanti": mancanti}


def macro(oggi: date) -> dict:
    token = os.environ.get("MDA_TOKEN", "").strip()
    if not token:
        return {"disponibile": False, "motivo": "archivio non configurato"}
    try:
        # Il tag 'latest' può identificare una fotografia mensile, non la serie giornaliera.
        release = json.loads(_scarica(f"{_ARCHIVIO}/tags/archivio", 1_000_000, token))
        asset = next(a for a in release["assets"] if a["name"] == "csv.zip")
        url = f"{_ARCHIVIO}/assets/{int(asset['id'])}"
        dati = _scarica(url, 40_000_000, token, binario=True)
        if asset["digest"] != "sha256:" + hashlib.sha256(dati).hexdigest():
            raise ValueError("checksum della release non valido")
        return _indicatori(dati, oggi)
    except _ERRORI + (StopIteration, BadZipFile, csv.Error, RuntimeError):
        return {"disponibile": False, "motivo": "archivio assente o non leggibile"}


def leggi(oggi: date, impostazioni: dict, *, archivio: Path | None = None) -> dict:
    risultato = regime(oggi, impostazioni.get("eta_massima_giorni", 4), archivio=archivio)
    risultato["macro"] = macro(oggi)
    return risultato
