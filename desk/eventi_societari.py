"""Eventi societari che spostano il prezzo senza cambiare il valore per l'azionista (B-185).

Uno scorporo, un frazionamento o uno stacco straordinario fanno scendere (o salire) la quotazione il giorno
dello stacco. Gli stop e le soglie delle tesi sono scritti nei termini del giorno di apertura: senza rettifica una
tesi long su Siemens risulterebbe «persa» il 30/4/2027 solo perché l'azione perde Healthineers.

`config/eventi_societari.yaml` elenca gli eventi. `data` è il primo giorno di quotazione senza il diritto (ex);
`fattore` è prezzo dopo / prezzo prima (frazionamento 2:1 → 0,5). In alternativa `valore` è quanto riceve
l'azionista per azione, nella valuta del titolo: il fattore è 1 − valore / ultima chiusura prima dello stacco. Un
evento senza né l'uno né l'altro è «atteso»: dalla sua data la tesi non si giudica finché il fattore non c'è, così
lo stacco non viene scambiato per uno stop.

Le chiusure dalla data in poi si riportano ai termini dell'apertura dividendole per il fattore. `soglie_nette`
elenca le tesi la cui condizione di successo è già scritta nei termini dopo l'evento: per loro si rettifica solo lo
stop. I dividendi ordinari non si mettono: gli stop si leggono, come sui grafici, senza rettificarli.
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, model_validator

FILE = Path(__file__).resolve().parent.parent / "config" / "eventi_societari.yaml"
_SOLO_RIBASSO = {"scorporo", "dividendo_straordinario"}


class Evento(BaseModel):
    ticker: str
    data: date
    tipo: str
    fattore: float | None = None
    valore: float | None = None
    descrizione: str = ""
    fonte: str = ""
    soglie_nette: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _controlla(self):
        for nome in ("fattore", "valore"):
            v = getattr(self, nome)
            if v is not None and not (math.isfinite(v) and v > 0):
                raise ValueError(f"{self.ticker} {self.data}: {nome} deve essere positivo")
        if self.fattore is not None and self.tipo in _SOLO_RIBASSO and self.fattore >= 1:
            raise ValueError(f"{self.ticker} {self.data}: un {self.tipo} ha fattore sotto 1")
        return self


def carica(file: Path | None = None) -> dict[str, list[Evento]]:
    file = file or FILE
    if not file.is_file():
        return {}
    voci = (yaml.safe_load(file.read_text(encoding="utf-8")) or {}).get("eventi") or []
    eventi: dict[str, list[Evento]] = {}
    for v in voci:
        e = Evento(**v)
        eventi.setdefault(e.ticker, []).append(e)
    for lista in eventi.values():
        lista.sort(key=lambda e: e.data)
    return eventi


def _fattore(e: Evento, prezzi: dict[date, float]) -> float | None:
    if e.fattore is not None:
        return e.fattore
    if e.valore is None:
        return None
    prima = max((g for g in prezzi if g < e.data), default=None)
    if prima is None or e.valore >= prezzi[prima]:
        return None
    return 1 - e.valore / prezzi[prima]


def rettifica(prezzi: dict[date, float], eventi: list[Evento], aperta_il: date,
              fino: date | None = None) -> tuple[dict[date, float], float, str | None]:
    """(chiusure nei termini dell'apertura, fattore totale fino a `fino`, motivo dell'attesa o None).
    Con un evento atteso la serie si ferma al giorno prima."""
    serie = dict(prezzi)
    totale = 1.0
    for e in eventi:
        if e.data <= aperta_il or (fino and e.data > fino):
            continue
        f = _fattore(e, prezzi)
        if f is None:
            serie = {g: p for g, p in serie.items() if g < e.data}
            return serie, totale, f"evento societario del {e.data.strftime('%d/%m/%Y')} ({e.tipo}) senza fattore"
        serie = {g: (p / f if g >= e.data else p) for g, p in serie.items()}
        totale *= f
    return serie, totale, None


def nette(eventi: list[Evento], id_tesi: str, aperta_il: date, fino: date) -> float:
    """Fattore degli eventi già compresi nella soglia di una tesi (1 se nessuno)."""
    f = 1.0
    for e in eventi:
        if aperta_il < e.data <= fino and id_tesi in e.soglie_nette and e.fattore:
            f *= e.fattore
    return f
