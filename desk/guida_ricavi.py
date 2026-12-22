"""B-206. Il consenso dei ricavi è dentro la guida che la società ha dato?

Il 22/12/2026 un multiplo di SoundHound era calcolato su ricavi 2027 di 270 M$ mentre la società guida 350-400 M$:
la stima non aveva ancora dentro un'acquisizione e niente lo segnalava. Qui la forchetta dei ricavi, letta
dall'allegato 99.1 dell'ultimo 8-K dei conti (SEC, gratuita), si confronta con il consenso dello **stesso periodo**
di `desk/stime.py`. Oltre il 5% fuori dalla forchetta la stima è «fuori guida»: non per forza sbagliata, ma da capire
prima di usarla in un multiplo.

Gira nel motore del mattino pubblico, prima delle stime, e scrive `dati/guida_ricavi/ultimo.json`. In caso di dubbio
non confronta. Restano fuori:
- valori singoli («circa 100 M$») e tabelle «in millions»: solo forchette e ±, che nei consuntivi non compaiono;
- ricavi di un segmento, e forchette che nella frase parlano d'altro (EBITDA, costi, cassa...);
- anni scritti da società che chiudono a gennaio o febbraio (NVIDIA chiama 2027 l'esercizio che Kroger chiama 2026);
- le settimane tra i conti annuali e il 10-K, quando non si sa se il consenso è già passato all'anno dopo;
- società estere che depositano 6-K.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from . import alternativi as al
from .config import Config
from .guidance import _GUIDA, _SCALA, _num, allegato_991, otto_k_risultati, testo_semplice

SOGLIA_PCT = 5.0        # scarto dal bordo della forchetta
SOSPETTO_PCT = 40.0     # oltre, è più probabile una lettura sbagliata che un consenso sbagliato
GIORNI_DI_ASSESTAMENTO = 3  # nei giorni dopo i conti gli analisti stanno ancora aggiornando
FILE = Path("guida_ricavi") / "ultimo.json"

_UNITA = r"(thousand|million|billion|bn|m|b)\b"
_N = r"([\d,]+(?:\.\d+)?)"
_FORCHETTA = (rf"\$\s?{_N}\s*(?:{_UNITA})?\s*(?:to|and|-|–|—|through)\s*\$?\s?{_N}\s*{_UNITA}"
              rf"|\$\s?{_N}\s*{_UNITA}\s*,?\s*(?:±|\+/-|plus or minus)\s*\$?\s?{_N}\s*(?:{_UNITA}|(%))")
_VOCE = r"(?:revenues?|net sales|total sales)"
_DIRITTO = re.compile(rf"\b{_VOCE}\b(?P<mezzo>[^;$]{{0,120}}?)(?P<f>{_FORCHETTA})", re.I)
_INVERSO = re.compile(rf"(?P<f>{_FORCHETTA})\s+(?:in|of)\s+(?P<prima>(?:[\w-]+\s+){{0,2}}){_VOCE}\b", re.I)
_ALTRO = re.compile(r"ebitda|income|earnings|margin|cash|capex|capital|expens|per share|\beps\b|cost|saving|synerg|"
                    r"profit|loss|backlog|bookings|billings|arr\b", re.I)
# parole che possono stare subito prima di «revenue» senza farne il ricavo di un segmento
_GENERICHE = {"total", "net", "our", "the", "consolidated", "its", "annual", "quarterly", "gaap", "year", "quarter",
              "expects", "expect", "expected", "for", "of", "and", "in", "that", "outlook", "guidance", "company",
              "overall", "anticipates", "anticipate", "projects", "forecasts", "generate", "with", "full-year", "sees"}
_ORDINALI = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_PERIODO = re.compile(r"\b(?:(?:first|second|third|fourth)[ -](?:fiscal )?quarter(?:(?: of)?(?: the)?"
                      r"(?: (?:fiscal|calendar|full))?(?: year)? 20\d\d)?|q[1-4](?:(?: of)?(?: fiscal)?(?: year)? 20\d\d)?|"
                      r"(?:full|fiscal)[ -]year(?: 20\d\d)?|fiscal 20\d\d|fy ?(?:20)?\d\d|20\d\d)\b", re.I)
_DATA_PRIMA = re.compile(r"(?:\d,|jan\w*|feb\w*|march|april|may|june|july|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*)\s*$", re.I)


def _valori(testo: str) -> tuple[float, float] | None:
    m = re.fullmatch(_FORCHETTA, testo, re.I)
    if not m:
        return None
    a, ua, b, ub, centro, uc, scarto, us, pct = m.groups()
    if a:
        basso, alto = _num(a) * _SCALA[(ua or ub).lower()], _num(b) * _SCALA[ub.lower()]
    else:
        c = _num(centro) * _SCALA[uc.lower()]
        d = c * _num(scarto) / 100 if pct else _num(scarto) * _SCALA[us.lower()]
        basso, alto = c - d, c + d
    return (round(basso, 2), round(alto, 2)) if 0 < basso <= alto else None


def _periodi(testo: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), re.sub(r"\s+", " ", m.group(0)).lower()) for m in _PERIODO.finditer(testo)
            if not (m.group(0)[:2] == "20" and _DATA_PRIMA.search(testo[:m.start()]))]


def _generico(prima: str) -> bool:
    """La parola che precede «revenue» non indica un segmento (cloud revenue, services revenue...)."""
    m = re.search(r"([\w-]+)\s*$", prima)
    return not m or m.group(1).lower() in _GENERICHE or bool(re.fullmatch(r"(?:fy ?)?\d+", m.group(1), re.I))


def forchette(testo: str) -> list[dict]:
    """Forchette dei ricavi totali nelle frasi di guida, ognuna con il periodo più vicino; la prima per periodo."""
    fuori: dict[str, dict] = {}
    inizio = 0
    for frase in re.split(r"(?<=[.;])\s+(?=[A-Z(•])", testo):
        pos = testo.index(frase, inizio)
        inizio = pos + len(frase)
        contesto = testo[max(0, pos - 300):pos]
        if not (_GUIDA.search(frase) or _GUIDA.search(contesto)):
            continue
        periodi = _periodi(frase)
        for regola in (_DIRITTO, _INVERSO):
            for m in regola.finditer(frase):
                g = m.groupdict()
                if regola is _DIRITTO:
                    buona = _generico(frase[:m.start()]) and not _ALTRO.search(g["mezzo"])
                else:
                    buona = _generico(g["prima"]) and not _ALTRO.search(g["prima"])
                valori = _valori(g["f"])
                if not buona or not valori:
                    continue
                if periodi:
                    periodo = min(periodi, key=lambda p: max(m.start() - p[1], p[0] - m.end(), 0))[2]
                else:
                    prima = _periodi(contesto)
                    periodo = prima[-1][2] if prima else None
                if periodo:
                    fuori.setdefault(periodo, {"periodo": periodo, "basso": valori[0], "alto": valori[1],
                                               "frase": frase[max(0, m.start() - 120):m.end() + 60].strip()})
    return list(fuori.values())


# ---------------------------------------------------------------- periodi

def fine_esercizio(submissions: dict, oggi: date) -> date | None:
    """Chiusura dell'ultimo esercizio con il 10-K depositato; None se i conti dell'anno dopo sono già usciti senza 10-K."""
    r = (submissions.get("filings") or {}).get("recent") or {}
    chiusure = [d for f, d in zip(r.get("form", []), r.get("reportDate", [])) if f == "10-K" and d]
    if not chiusure:
        return None
    fine = date.fromisoformat(max(chiusure))
    prossima = fine + timedelta(days=365)
    if oggi > prossima + timedelta(days=150):
        return None
    if any(date.fromisoformat(d["data"]) > prossima for d in otto_k_risultati(submissions, oggi, 150)):
        return None
    return fine


def _anno(periodo: str) -> int | None:
    m = re.search(r"20\d\d|(?<=fy)\d\d$|(?<=fy )\d\d$", periodo)
    return None if not m else int(m.group(0)) if len(m.group(0)) == 4 else 2000 + int(m.group(0))


def periodo_yahoo(periodo: str, pubblicata: date, fine: date) -> str | None:
    """Il periodo della guida nei nomi del consenso (trimestre in corso, esercizio in corso, prossimo); None nel dubbio."""
    if not fine < pubblicata:
        return None
    anno = _anno(periodo)
    salto = 0
    if anno is not None:
        etichetta = fine - timedelta(days=10)  # 52/53 settimane: una chiusura ai primi di gennaio è l'anno prima
        if etichetta.month in (1, 2):
            return None
        salto = anno - (etichetta.year + 1)
    m = re.match(r"(first|second|third|fourth)|q([1-4])", periodo)
    if m:
        numero = _ORDINALI.get(m.group(1) or "") or int(m.group(2))
        in_corso = int((pubblicata - fine).days / 91.3) + 1
        return "0q" if numero == in_corso and salto == 0 else None
    return {0: "0y", 1: "+1y"}.get(salto)


# ---------------------------------------------------------------- confronto

def fuori_guida(guida: dict | None, foto: dict, oggi: date) -> list[dict]:
    """Periodi in cui il consenso dei ricavi sta oltre SOGLIA_PCT fuori dalla forchetta della società."""
    if not guida or (oggi - date.fromisoformat(guida["data"])).days < GIORNI_DI_ASSESTAMENTO:
        return []
    fuori = []
    for v in guida.get("voci") or []:
        c = foto.get(v.get("yahoo")) or {}
        consenso = c.get("ricavi")
        if not consenso or c.get("valuta") != "USD":
            continue
        bordo = v["basso"] if consenso < v["basso"] else v["alto"] if consenso > v["alto"] else None
        scarto = 100 * (consenso / bordo - 1) if bordo else 0.0
        if abs(scarto) > SOGLIA_PCT:
            fuori.append({"yahoo": v["yahoo"], "periodo": v["periodo"], "consenso": consenso, "basso": v["basso"],
                          "alto": v["alto"], "scarto_pct": round(scarto, 1), "data": guida["data"], "url": guida["url"],
                          "da_verificare": abs(scarto) > SOSPETTO_PCT})
    return fuori


def messaggio(ticker: str, f: dict) -> str:
    if f["yahoo"] == "0q":
        quando = "del trimestre in corso"
    else:
        quando = str(_anno(f["periodo"]) or "dell'esercizio in corso")
    div, unita, dec = (1e9, "Mrd$", 1) if f["alto"] >= 1e10 else (1e6, "M$", 0)

    def n(x: float) -> str:
        return f"{x / div:,.{dec}f}".translate(str.maketrans(",.", ".,"))
    coda = "; scarto molto grande, controllare il comunicato" if f["da_verificare"] else ""
    scarto = f"{f['scarto_pct']:+.1f}%".replace(".", ",")
    return (f"{ticker}: ricavi attesi {quando} a {n(f['consenso'])} {unita}, la società guida "
            f"{n(f['basso'])}-{n(f['alto'])} {unita} (comunicato del {date.fromisoformat(f['data']):%d/%m/%Y}): "
            f"{scarto} dal bordo{coda}")


# ---------------------------------------------------------------- giro pubblico

def leggi(config: Config) -> dict[str, dict]:
    """Ticker → ultima guida letta; {} se il file manca o è illeggibile."""
    try:
        return json.loads((config.cartella_dati / FILE).read_text(encoding="utf-8")).get("titoli") or {}
    except (OSError, ValueError):
        return {}


def _titolo(cik: int, oggi: date, prima: dict | None, http: Callable[[str], bytes]) -> dict | None:
    sub = json.loads(http(al.SEC_SUBMISSIONS.format(cik=cik)))
    depositi, fine = otto_k_risultati(sub, oggi), fine_esercizio(sub, oggi)
    if not depositi or fine is None:
        return None
    d = depositi[0]
    if prima and prima.get("accesso") == d["accesso"]:  # comunicato già letto: cambia solo il periodo
        url, voci = prima["url"], prima["voci"]
    else:
        nome = allegato_991(json.loads(http(al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file="index.json"))))
        if not nome:
            return None
        url = al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file=nome)
        voci = forchette(testo_semplice(http(url)))
    pubblicata = date.fromisoformat(d["data"])
    return {"data": d["data"], "accesso": d["accesso"], "url": url, "fine_esercizio": fine.isoformat(),
            "voci": [{**v, "yahoo": periodo_yahoo(v["periodo"], pubblicata, fine)} for v in voci]}


def raccogli(config: Config, oggi: date | None = None, simboli: list[str] | None = None,
             http: Callable[[str], bytes] | None = None) -> dict:
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli
    from .sec_correnti import http_sec  # con il contatto dichiarato: senza, la SEC risponde 403

    http, oggi = http or http_sec, oggi or date.today()
    elenco = simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)
    mappa = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(http(al.SEC_TICKERS)).values()}
    prima, titoli, errori = leggi(config), {}, {}
    usa = [t for t in elenco if al.usa(t) and t in mappa]
    for t in usa:
        try:
            r = _titolo(mappa[t], oggi, prima.get(t), http)
        except Exception as e:  # noqa: BLE001 - un titolo illeggibile non ferma gli altri
            errori[t] = f"{type(e).__name__}: {e}"[:200]
            continue
        if r:
            titoli[t] = r
    if usa and len(errori) == len(usa):  # l'ultimo file buono resta dov'è
        raise ValueError(f"nessuna guida letta ({len(errori)} errori, es. {next(iter(errori.values()))})")
    esito = {"data": oggi.isoformat(), "fonte": "SEC, allegato 99.1 degli 8-K con i conti", "titoli": titoli,
             "errori": errori}
    f = config.cartella_dati / FILE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return esito
