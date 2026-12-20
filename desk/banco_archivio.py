"""Prezzi del banco dalla release giornaliera di Sbirrondi/market-data-archive.

Il catalogo Fxx definisce l'universo. I CSV in serie/ contengono l'ultima
revisione, perciò il banco legge solo vintage/ e applica il vincolo temporale
a ogni singola chiusura, anche nel campione di addestramento.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
import zlib
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

import pandas as pd

from . import fonti_esterne as fonti


_LIMITE = 40_000_000  # come per gli indicatori macro in fonti_esterne
_ERRORI = fonti._ERRORI + (StopIteration, BadZipFile, csv.Error, zlib.error, RuntimeError)


def _leggi(percorso: Path) -> bytes:
    with percorso.open("rb") as file:
        dati = file.read(_LIMITE + 1)
    if len(dati) > _LIMITE:
        raise ValueError("archivio troppo grande")
    return dati


def _release(cartella: Path) -> bytes:
    token = os.environ.get("MDA_TOKEN", "").strip()
    url = fonti._ARCHIVIO
    release = json.loads(fonti._scarica(f"{url}/tags/archivio", 1_000_000, token))
    asset = next(a for a in release["assets"] if a["name"] == "csv.zip")
    digest = asset["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("digest mancante o non valido")

    # Il tag resta lo stesso mentre l'asset cambia. Anche la copia locale va
    # confrontata con il digest della release corrente a ogni esecuzione.
    cache = cartella / "csv.zip"
    try:
        dati = _leggi(cache)
    except (OSError, ValueError):
        dati = b""
    if dati and "sha256:" + hashlib.sha256(dati).hexdigest() == digest:
        return dati

    dati = fonti._scarica(f"{url}/assets/{int(asset['id'])}", _LIMITE, token, binario=True)
    if "sha256:" + hashlib.sha256(dati).hexdigest() != digest:
        raise ValueError("checksum della release non valido")
    cartella.mkdir(parents=True, exist_ok=True)
    file = NamedTemporaryFile(dir=cartella, delete=False)
    temporaneo = Path(file.name)
    try:
        with file:
            file.write(dati)
        temporaneo.replace(cache)
    finally:
        temporaneo.unlink(missing_ok=True)
    return dati


def _prezzi(archivio: ZipFile, codice: str, oggi: date) -> pd.Series:
    prezzi = {}
    for riga in fonti._csv(archivio, f"vintage/{codice}.csv"):
        seduta = date.fromisoformat(riga["periodo"])
        # Un prezzo pubblicato in ritardo non è negoziabile alla vecchia
        # data. Scartiamo anche le stime e le revisioni successive.
        if (seduta > oggi or riga["noto_dal"] != seduta.isoformat()
                or riga["qualita"] not in {"mercato", "osservato"}):
            continue
        valore = float(riga["valore"])
        if not math.isfinite(valore) or valore <= 0:
            raise ValueError("prezzo non valido")
        if seduta in prezzi and prezzi[seduta] != valore:
            raise ValueError("chiusure discordanti")
        prezzi[seduta] = valore

    serie = pd.Series(prezzi, name=codice, dtype=float)
    serie.index = pd.DatetimeIndex(serie.index)
    return serie.sort_index()


def _mercati(archivio: ZipFile, oggi: date) -> tuple[dict[str, pd.Series], dict]:
    serie, mercati = {}, {}
    for voce in fonti._csv(archivio, "catalogo.csv"):
        if not re.fullmatch(r"F[0-9]+", voce["N."]):
            continue
        codice = voce["id"]
        if not codice or codice in mercati:
            raise ValueError("identificatore di mercato assente o duplicato")
        info = mercati[codice] = {
            "numero": voce["N."], "tipo": voce["Tipo"], "nome": voce["Voce di Vincenzo / nome"],
            "codice": voce["Codice"], "fonte": voce["Fonte"],
            "valuta": voce["Valuta"], "rendimento": voce["Rendimento"],
            "ricostruita": voce["Tipo"] == "R", "proxy": voce["Tipo"] == "P",
        }
        if voce["Frequenza"] != "D":
            info["errore"] = "Frequenza diversa dalla giornaliera."
            continue
        try:
            prezzi = _prezzi(archivio, codice, oggi)
        except KeyError:
            info["errore"] = "Storico vintage assente o incompleto."
            continue
        except _ERRORI:
            info["errore"] = "Storico illeggibile, con prezzi non validi o discordanti."
            continue
        if prezzi.empty:
            info["errore"] = "Nessuna chiusura osservata e nota nella seduta."
            continue
        serie[codice] = prezzi
        info.update(barre=len(prezzi), prima=prezzi.index[0].date().isoformat(),
                    ultima=prezzi.index[-1].date().isoformat())
    if not mercati:
        raise ValueError("catalogo finanziario vuoto")
    return serie, mercati


def carica(cartella: Path, oggi: date, *, locale: Path | None = None) -> tuple[dict[str, pd.Series], dict]:
    """Legge un unico csv.zip, da cache verificata o da un file indicato offline.

    La cache contiene dati privati. Il secondo valore restituito è l'unico
    destinato al report e non contiene prezzi, credenziali o percorsi locali.
    """
    try:
        dati = _leggi(locale) if locale is not None else _release(cartella)
        with ZipFile(io.BytesIO(dati)) as archivio:
            serie, mercati = _mercati(archivio, oggi)
    except _ERRORI:
        # Anche un errore HTTP può riportare URL firmati o altri dati riservati.
        raise ValueError("market-data-archive indisponibile o non verificabile.") from None
    return serie, {
        "origine": "market-data-archive",
        "sha256": hashlib.sha256(dati).hexdigest(),
        "mercati": mercati,
    }
