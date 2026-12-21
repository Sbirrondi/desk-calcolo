"""B-140. Pressione di copertura storica dai rapporti COT Legacy della CFTC (soli future).

Pressione di copertura (de Roon, Nijman e Veld 2000; Basu e Miffre 2013): (corti − lunghi) / (lunghi + corti) dei
commerciali, cioè di chi copre una produzione o un consumo. Positiva = produttori netti corti, che pagano un premio a
chi compra i future. Il dato è del martedì e la CFTC lo pubblica il venerdì pomeriggio (ora di New York): nel
backtest vale solo dal lunedì dopo. Gli archivi annuali riportano la data di osservazione e non la pubblicazione
vera: nelle chiusure del governo USA (ottobre 2013, dicembre 2018-gennaio 2019) i rapporti sono usciti in ritardo, e
lì il backtest li usa qualche settimana prima del possibile.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, timedelta
from functools import lru_cache
from zipfile import ZipFile

import pandas as pd

ARCHIVIO = "https://www.cftc.gov/files/dea/history/deacot{anno}.zip"
PRIMO_ANNO = 2005
_ALIAS = ("asofdateinformyyyymmdd", "cftccontractmarketcode", "commercialpositionslongall",
          "commercialpositionsshortall")
Osservazioni = dict[date, tuple[int, int]]


def leggi_commerciali(dati: bytes, codici: set[str] | None = None) -> dict[str, Osservazioni]:
    """Lunghi e corti dei commerciali per contratto e data dal file annual.txt (ZIP ufficiale o testo)."""
    if dati.startswith(b"PK"):
        with ZipFile(io.BytesIO(dati)) as z:
            testi = [f for f in z.infolist() if f.filename.lower().endswith(".txt")]
            # di solito annual.txt; in alcuni anni d'archivio il file ha un altro nome: si prende l'unico .txt
            file = next((f for f in testi if f.filename.lower() == "annual.txt"), testi[0] if len(testi) == 1 else None)
            if file is None or file.file_size > 64_000_000:
                raise ValueError(f"File annuale assente o troppo grande: {[f.filename for f in z.infolist()]}")
            dati = z.read(file)
    lettore = csv.reader(io.StringIO(dati.decode("utf-8-sig", errors="replace")), skipinitialspace=True)
    nomi = [re.sub("[^a-z0-9]", "", s.lower()) for s in next(lettore, [])]
    try:
        colonne = [nomi.index(a) for a in _ALIAS]
    except ValueError as e:
        raise ValueError("Colonne COT Legacy mancanti") from e
    serie: dict[str, Osservazioni] = {}
    for riga in lettore:
        try:
            giorno, codice, lunghi, corti = (riga[i].strip() for i in colonne)
            if codici is not None and codice not in codici:
                continue
            osservazione = date.fromisoformat(giorno[:10]), int(lunghi), int(corti)
        except (ValueError, IndexError):
            continue
        if min(osservazione[1:]) < 0 or sum(osservazione[1:]) == 0:
            continue
        serie.setdefault(codice, {})[osservazione[0]] = osservazione[1:]
    return serie


def disponibile_dal(osservazione: date) -> date:
    """Il lunedì dopo il venerdì di pubblicazione (il dato del martedì esce il venerdì dopo la chiusura europea)."""
    venerdi = osservazione + timedelta(days=(4 - osservazione.weekday()) % 7)
    return venerdi + timedelta(days=3)


def serie_pressione(osservazioni: Osservazioni, fino: date | None = None) -> pd.Series:
    """Pressione di copertura su ogni giorno feriale, dal giorno in cui il dato si poteva usare."""
    if not osservazioni:
        return pd.Series(dtype=float)
    valori = {pd.Timestamp(disponibile_dal(d)): (corti - lunghi) / (lunghi + corti)
              for d, (lunghi, corti) in sorted(osservazioni.items())}
    s = pd.Series(valori).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    fine = max(s.index.max(), pd.Timestamp(fino or date.today()))
    giorni = pd.bdate_range(s.index.min(), fine)
    return s.reindex(s.index.union(giorni)).ffill().reindex(giorni)


@lru_cache(maxsize=None)
def _anno(anno: int) -> dict[str, Osservazioni]:  # pragma: no cover - rete, gira solo nelle Actions
    from .fonti_quant import _scarica

    return leggi_commerciali(_scarica(ARCHIVIO.format(anno=anno)))


def storico_pressione(codice: str) -> pd.Series:  # pragma: no cover - rete, gira solo nelle Actions
    """Sorgente `cot:<CODICE>` dei portafogli (es. cot:088691 per l'oro)."""
    osservazioni: Osservazioni = {}
    for anno in range(PRIMO_ANNO, date.today().year + 1):
        try:
            osservazioni.update(_anno(anno).get(codice, {}))
        except Exception as e:
            # a inizio gennaio l'archivio dell'anno nuovo può non esserci ancora; i primi anni servono solo a
            # riempire la finestra prima del 2011 (gli ETF più giovani): si va avanti e lo si dice nel log
            if PRIMO_ANNO + 3 <= anno < date.today().year:
                raise
            print(f"cot: archivio {anno} non letto ({e}), si va avanti")
    if not osservazioni:
        raise ValueError(f"cot: nessun dato per il contratto {codice}")
    return serie_pressione(osservazioni)
