"""B-142. Volume short giornaliero della FINRA (Reg SHO, file pubblici dal 2009) per i backtest.

Ogni sera la FINRA pubblica per ogni titolo il volume venduto allo scoperto e il volume totale riportati ai suoi
sistemi (scambi fuori borsa e internalizzatori, non tutto il mercato). Il file consolidato `CNMSshvol<data>.txt`
somma le sedi; per gli anni in cui manca si sommano i file delle singole sedi (FNSQ, FNQC, FNYX, FNRA, FORF).

Gira nel repo pubblico `desk-calcolo` (il container di Claude non raggiunge cdn.finra.org): l'archivio tiene solo i
simboli scelti, un CSV per anno in `dati/finra/volume_short/`, e si allunga senza riscaricare i giorni già presenti.
La quota short di una seduta si conosce dopo la chiusura: nei backtest vale dalla seduta dopo.
"""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd

URL = "https://cdn.finra.org/equity/regsho/daily/{sede}shvol{giorno}.txt"
SEDI = ("FNSQ", "FNQC", "FNYX", "FNRA", "FORF")
CARTELLA = Path("dati") / "finra" / "volume_short"
SIMBOLI = frozenset({"SPY", "QQQ", "IWM", "DIA",
                     "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"})  # B-171: i 9 settori storici
ALIAS = {"QQQQ": "QQQ"}  # il Nasdaq 100 si chiamava QQQQ fino al 23/3/2011
INTESTAZIONE = "data,simbolo,short,totale,fonte"
GREZZO = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/dati/finra/volume_short/{anno}.csv"
PRIMO_ANNO = 2009

Giorno = dict[str, tuple[int, int]]


def leggi(testo: str, simboli: set[str] | frozenset[str]) -> Giorno:
    """Volume short e totale dei simboli scelti da un file giornaliero (colonne riconosciute dal nome)."""
    righe = csv.reader(io.StringIO(testo), delimiter="|")
    nomi = [x.strip().lower() for x in next(righe, [])]
    try:
        i_s, i_short, i_tot = nomi.index("symbol"), nomi.index("shortvolume"), nomi.index("totalvolume")
    except ValueError:
        return {}
    uscita: Giorno = {}
    for r in righe:
        try:
            s = r[i_s].strip()
            s = ALIAS.get(s, s)
            if s in simboli:
                uscita[s] = (int(float(r[i_short])), int(float(r[i_tot])))
        except (IndexError, ValueError):
            continue
    return uscita


def giorno(http: Callable[[str], bytes], g: date, simboli) -> tuple[str, Giorno] | None:
    """Il consolidato se c'è, altrimenti la somma delle sedi; None se quel giorno non c'è nessun file."""
    stringa = g.strftime("%Y%m%d")
    try:
        dati = leggi(http(URL.format(sede="CNMS", giorno=stringa)).decode("utf-8", "replace"), simboli)
        if dati:
            return "CNMS", dati
    except Exception:  # noqa: BLE001  (404/403 per i giorni senza file)
        pass
    somma: Giorno = {}
    usate = []
    for sede in SEDI:
        try:
            dati = leggi(http(URL.format(sede=sede, giorno=stringa)).decode("utf-8", "replace"), simboli)
        except Exception:  # noqa: BLE001
            continue
        if not dati:
            continue
        usate.append(sede)
        for s, (corto, tot) in dati.items():
            a, b = somma.get(s, (0, 0))
            somma[s] = (a + corto, b + tot)
    return ("+".join(usate), somma) if somma else None


def sedi(riga: str) -> int:
    """Quante fonti FINRA sommate nella riga (consolidato = tutte)."""
    fonte = riga.rsplit(",", 1)[-1].strip()
    return 99 if fonte == "CNMS" else len([x for x in fonte.split("+") if x])


def _giorni_presenti(f: Path) -> dict[str, set[str]]:
    """Per ogni giorno in archivio i simboli che ci sono."""
    if not f.exists():
        return {}
    out: dict[str, set[str]] = {}
    for r in f.read_text(encoding="utf-8").splitlines()[1:]:
        if r:
            giorno, simbolo = r.split(",", 2)[:2]
            out.setdefault(giorno, set()).add(simbolo)
    return out


def aggiorna(http: Callable[[str], bytes], dal: date, al: date, radice: Path = Path("."),
             simboli=SIMBOLI, massimo: int | None = None, paralleli: int = 1) -> int:
    """Aggiunge all'archivio i giorni feriali da `dal` ad `al` (esclusi) che mancano; ritorna i giorni scritti.
    `massimo` limita i giorni cercati in una corsa (l'archivio si allunga a rate), `paralleli` le richieste insieme."""
    cartella = radice / CARTELLA
    cartella.mkdir(parents=True, exist_ok=True)
    presenti: dict[int, set[str]] = {}
    da_cercare = []
    g = dal
    while g < al and (massimo is None or len(da_cercare) < massimo):
        if g.weekday() < 5:
            if g.year not in presenti:
                presenti[g.year] = _giorni_presenti(cartella / f"{g.year}.csv")
            if not set(simboli) <= presenti[g.year].get(g.isoformat(), set()):
                da_cercare.append(g)  # giorno nuovo o simbolo aggiunto all'elenco dopo
        g += timedelta(days=1)
    if paralleli > 1:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(paralleli) as ex:
            esiti = list(ex.map(lambda x: giorno(http, x, simboli), da_cercare))
    else:
        esiti = [giorno(http, x, simboli) for x in da_cercare]
    nuove: dict[int, list[str]] = {}
    scritti = 0
    for g, esito in zip(da_cercare, esiti):
        if esito:
            fonte, dati = esito
            nuove.setdefault(g.year, []).extend(f"{g.isoformat()},{s},{a},{b},{fonte}" for s, (a, b) in sorted(dati.items()))
            scritti += 1
    for anno, righe in nuove.items():
        f = cartella / f"{anno}.csv"
        vecchie = f.read_text(encoding="utf-8").splitlines()[1:] if f.exists() else []
        per_chiave = {tuple(r.split(",", 2)[:2]): r for r in vecchie}
        for r in righe:  # il dato nuovo vince solo se non conta meno sedi (22/12: riscaricando un settore,
            k = tuple(r.split(",", 2)[:2])  # le righe di SPY scritte con FNSQ+FNYX tornavano con la sola FNSQ)
            if k not in per_chiave or sedi(r) >= sedi(per_chiave[k]):
                per_chiave[k] = r
        f.write_text("\n".join([INTESTAZIONE, *sorted(per_chiave.values())]) + "\n", encoding="utf-8")
    return scritti


def serie(testi: list[str], simbolo: str) -> pd.Series:
    """Quota short (short / totale) del simbolo, indicizzata alla seduta in cui si può usare (quella dopo)."""
    tabelle = [pd.read_csv(io.StringIO(t)) for t in testi if t.strip()]
    if not tabelle:
        return pd.Series(dtype=float)
    df = pd.concat(tabelle)
    df = df[(df["simbolo"] == simbolo) & (df["totale"] > 0)].drop_duplicates("data", keep="last")
    quota = pd.Series((df["short"] / df["totale"]).to_numpy(), index=pd.to_datetime(df["data"])).sort_index()
    quota.index = quota.index + pd.offsets.BDay(1)
    return quota


def storico_finra(simbolo: str, radice: Path = Path(".")) -> pd.Series:  # pragma: no cover - disco o rete
    """Sorgente `finra:<SIMBOLO>`: l'archivio locale (repo pubblico) o la copia su raw.githubusercontent.com."""
    cartella = radice / CARTELLA
    if cartella.exists() and any(cartella.glob("*.csv")):
        testi = [f.read_text(encoding="utf-8") for f in sorted(cartella.glob("*.csv"))]
    else:
        from .fonti_quant import _scarica

        testi = []
        for anno in range(PRIMO_ANNO, date.today().year + 1):
            try:
                testi.append(_scarica(GREZZO.format(anno=anno)).decode("utf-8"))
            except Exception:  # noqa: BLE001  (anno non ancora in archivio)
                continue
    s = serie(testi, simbolo)
    if s.empty:
        raise ValueError(f"finra: nessun dato per {simbolo}")
    return s


def http_finra(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "desk-calcolo (github.com/Sbirrondi/desk-calcolo)"}),
                 timeout=30) as r:
        return r.read(60_000_000)
