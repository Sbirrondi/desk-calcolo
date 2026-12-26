"""B-166. Indice delle corse del repo pubblico desk-calcolo per l'Hub.

Alla fine di ogni workflow del repo pubblico `desk indice-corsa` scrive `dati/indice-hub/<flusso>.json`: nome della
corsa, data e ora UTC, esito (success, failure, cancelled), file di `dati/` scritti e data dell'ultimo successo. Un file
per workflow, così due corse che salvano insieme non litigano sullo stesso file nel `git pull --rebase`.

Nel privato `assembla` (dopo `calcolo_pubblico.py importa`) e `importa` (dentro `desk mattino-importa`, via
raw.githubusercontent.com) uniscono le corse in `dati/indice-hub.json`, che leggono la pagina Dati (B-164,
`desk/freschezza.py`) e il Banco di prova dell'Hub (B-158). Solo nomi di file e date: niente dati personali.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

CARTELLA = Path("dati/indice-hub")
INDICE = Path("dati/indice-hub.json")
ESITI = ("success", "failure", "cancelled")
FLUSSI = {
    "catene-opzioni.yml": "Catene di opzioni a mercato aperto",
    "backtest.yml": "Backtest delle strategie", "banco.yml": "Banco di prova", "cftc.yml": "Posizionamento CFTC",
    "chiusure.yml": "Chiusure del mattino", "finra.yml": "Short interest FINRA", "mattino.yml": "Dati macro del mattino",
    "paper.yml": "Campionato di paper trading", "robustezza.yml": "Robustezza delle promosse",
    "sec-correnti.yml": "Depositi SEC correnti", "sensori.yml": "Opzioni, Polymarket e settori",
    "setaccio.yml": "Setaccio notturno", "volume-short.yml": "Volume short FINRA",
}
_NOME = re.compile(r"^[a-z0-9][a-z0-9-]*\.yml$")


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _file_corsa(radice: Path, flusso: str) -> Path:
    return Path(radice) / CARTELLA / (flusso[:-4] + ".json")


def file_cambiati(radice: Path) -> list[str]:
    """File sotto `dati/` cambiati o nuovi nel lavoro (prima del commit del workflow), senza l'indice stesso."""
    out = subprocess.run(["git", "-C", str(radice), "status", "--porcelain", "--untracked-files=all", "--", "dati"],
                         capture_output=True, text=True, check=True).stdout
    righe = [r[3:].strip().split(" -> ")[-1].strip('"') for r in out.splitlines() if len(r) > 3]
    return sorted(r for r in righe if r.startswith("dati/") and not r.startswith(str(CARTELLA) + "/")
                  and r != str(INDICE))


def registra(radice: Path, flusso: str, esito: str, file: list[str] | None = None,
             quando: datetime | None = None) -> dict:
    if not _NOME.match(flusso or ""):
        raise ValueError(f"flusso non valido: {flusso!r}")
    if esito not in ESITI:
        raise ValueError(f"esito non valido: {esito!r} (atteso {', '.join(ESITI)})")
    quando = quando or datetime.now(timezone.utc)
    p = _file_corsa(radice, flusso)
    prima = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    data = quando.astimezone(timezone.utc).date().isoformat()
    corsa = {"flusso": flusso, "nome": FLUSSI.get(flusso, flusso[:-4]), "data": data, "quando_utc": _iso(quando),
             "esito": esito, "file": sorted(set(file or [])),
             "ultimo_successo": data if esito == "success" else prima.get("ultimo_successo")}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(corsa, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return corsa


def assembla(radice: Path) -> dict:
    corse = {}
    for p in sorted((Path(radice) / CARTELLA).glob("*.json")):
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(c, dict) and c.get("flusso"):
            corse[c["flusso"]] = c
    ind = {"aggiornato": max((c.get("quando_utc") or "" for c in corse.values()), default=None), "corse": corse}
    (Path(radice) / INDICE).parent.mkdir(parents=True, exist_ok=True)
    (Path(radice) / INDICE).write_text(json.dumps(ind, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ind


def importa(radice: Path, base: str, http: Callable[[str], bytes]) -> dict:
    """Scarica le corse note dal repo pubblico (quelle che mancano si saltano) e rifà l'indice."""
    for flusso in FLUSSI:
        rel = (CARTELLA / (flusso[:-4] + ".json")).as_posix()
        try:
            testo = http(base + rel)
            json.loads(testo)
        except Exception:  # noqa: BLE001 - una corsa che manca o non risponde non ferma l'importazione
            continue
        dest = Path(radice) / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(testo)
    return assembla(radice)
