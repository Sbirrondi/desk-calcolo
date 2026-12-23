"""Caricamento di configurazione (config/desk.yaml) e segreti (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

RADICE = Path(__file__).resolve().parent.parent
_YAML = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def leggi_yaml(testo: str) -> Any:
    """Come `yaml.safe_load`, con il lettore in C quando c'è (B-252): circa dieci volte più svelto sul registro."""
    return yaml.load(testo, Loader=_YAML)


@dataclass
class Config:
    radice: Path
    dati: dict[str, Any] = field(default_factory=dict)

    @property
    def modello(self) -> dict[str, Any]:
        return self.dati.get("modello", {})

    @property
    def mercato(self) -> list[dict[str, str]]:
        return self.dati.get("mercato", []) or []

    @property
    def watchlist(self) -> list[dict[str, str]]:
        """Watchlist da config/watchlist.yaml (o, in mancanza, dalla chiave in desk.yaml)."""
        file = self.radice / "config" / "watchlist.yaml"
        if file.exists():
            dati = leggi_yaml(file.read_text(encoding="utf-8")) or {}
            elenco = dati.get("watchlist", []) or []
        else:
            elenco = self.dati.get("watchlist", []) or []
        visti, unici = set(), []
        for w in elenco:  # niente doppioni
            if w.get("ticker") and w["ticker"] not in visti:
                visti.add(w["ticker"])
                unici.append(w)
        return unici

    @property
    def brief(self) -> dict[str, Any]:
        return self.dati.get("brief", {}) or {}

    @property
    def cartella_tesi(self) -> Path:
        return self.radice / "tesi"

    @property
    def cartella_dati(self) -> Path:
        return self.radice / "dati"

    @property
    def cartella_brief(self) -> Path:
        return self.radice / "brief"

    @property
    def cartella_analisi(self) -> Path:
        return self.radice / "analisi"

    @property
    def manuale_analista(self) -> Path:
        return self.radice / "agenti" / "analista_azionario" / "MANUALE.md"


def carica_config(radice: Path | None = None) -> Config:
    radice = Path(radice or os.environ.get("DESK_RADICE") or RADICE)
    load_dotenv(radice / ".env")
    percorso = radice / "config" / "desk.yaml"
    dati = leggi_yaml(percorso.read_text(encoding="utf-8")) if percorso.exists() else {}
    return Config(radice=radice, dati=dati or {})


def segreto(nome: str, default: str = "") -> str:
    return (os.environ.get(nome) or default).strip()
