"""B-206. Il consenso dei ricavi è dentro la guida che la società ha dato?

Il 22/12/2026 un multiplo di SoundHound era calcolato su ricavi 2027 di 270 M$ mentre la società guida 350-400 M$:
la stima non aveva ancora dentro un'acquisizione e niente lo segnalava. Qui la forchetta dei ricavi, letta
dall'allegato 99.1 dell'ultimo 8-K dei conti (SEC, gratuita), si confronta con il consenso dello **stesso periodo**
di `desk/stime.py`. Oltre il 5% fuori dalla forchetta la stima è «fuori guida»: non per forza sbagliata, ma da capire
prima di usarla in un multiplo.

Le guide arrivano da due parti e per ogni titolo vince la più recente:
- `dati/guida_ricavi/note.yaml`: scritte a mano da chi fa una nota di ricerca, con la nota da cui vengono;
- `dati/guida_ricavi/sec.json`: `desk guida-ricavi --sec`, nel workflow privato. La SEC risponde 403 alle Actions del
  repo pubblico (riprovato il 22/12), quindi questa parte resta ferma finché quelle private non ripartono.
Il confronto lo fa `stime.etichetta`, cioè `desk mattino-importa` ogni mattina.

In caso di dubbio non si confronta. Dalla lettura automatica restano fuori:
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

import yaml

from . import alternativi as al
from .config import Config
from .guidance import _GUIDA, _SCALA, _num, allegato_991, otto_k_risultati, testo_semplice

SOGLIA_PCT = 5.0        # scarto dal bordo della forchetta
SOSPETTO_PCT = 40.0     # oltre, è più probabile una lettura sbagliata che un consenso sbagliato
GIORNI_DI_ASSESTAMENTO = 3  # nei giorni dopo i conti gli analisti stanno ancora aggiornando
GIORNI_VALIDITA = 80        # poi arrivano i conti dopo: guida vecchia e periodi del consenso spostati
CARTELLA = Path("guida_ricavi")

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

def confronti(guida: dict | None, foto: dict, oggi: date) -> list[dict]:
    """Consenso dei ricavi contro la forchetta, per ogni periodo riconosciuto; scarto zero se è dentro."""
    if not guida or not GIORNI_DI_ASSESTAMENTO <= (oggi - date.fromisoformat(guida["data"])).days <= GIORNI_VALIDITA:
        return []
    out = []
    for v in guida.get("voci") or []:
        c = foto.get(v.get("yahoo")) or {}
        consenso = c.get("ricavi")
        if not consenso or c.get("valuta") != "USD":
            continue
        bordo = v["basso"] if consenso < v["basso"] else v["alto"] if consenso > v["alto"] else None
        scarto = 100 * (consenso / bordo - 1) if bordo else 0.0
        out.append({"yahoo": v["yahoo"], "periodo": v["periodo"], "consenso": consenso, "basso": v["basso"],
                    "alto": v["alto"], "scarto_pct": round(scarto, 1), "fuori": abs(scarto) > SOGLIA_PCT,
                    "data": guida["data"], "fonte": guida["fonte"], "avvertenza": v.get("avvertenza"),
                    "da_verificare": abs(scarto) > SOSPETTO_PCT})
    return out


def fuori_guida(guida: dict | None, foto: dict, oggi: date) -> list[dict]:
    """Solo i periodi in cui il consenso sta oltre SOGLIA_PCT fuori dalla forchetta della società."""
    return [c for c in confronti(guida, foto, oggi) if c["fuori"]]


def _it(x: float, cifre: int = 0, segno: bool = False) -> str:
    return f"{x:{'+' if segno else ''},.{cifre}f}".translate(str.maketrans(",.", ".,"))


def messaggio(ticker: str, f: dict) -> str:
    if f["yahoo"] == "0q":
        quando = "del trimestre in corso"
    else:
        quando = str(_anno(f["periodo"]) or "dell'esercizio in corso")
    div, unita, dec = (1e9, "Mrd$", 1) if f["alto"] >= 1e10 else (1e6, "M$", 0)
    coda = f"; {f['avvertenza']}" if f.get("avvertenza") else ""
    coda += "; scarto molto grande, controllare il comunicato" if f["da_verificare"] else ""
    return (f"{ticker}: ricavi attesi {quando} a {_it(f['consenso'] / div, dec)} {unita}, la società guida "
            f"{_it(f['basso'] / div, dec)}-{_it(f['alto'] / div, dec)} {unita} (comunicato del {date.fromisoformat(f['data']):%d/%m/%Y}): "
            f"{_it(f['scarto_pct'], 1, True)}% dal bordo{coda}")


# ---------------------------------------------------------------- lettura e raccolta

def _da_note(percorso: Path) -> dict[str, dict]:
    """Guide scritte a mano. Un errore di battitura deve fermare la lettura, non passare in silenzio."""
    fuori: dict[str, dict] = {}
    if not percorso.is_file():
        return fuori
    for n in yaml.safe_load(percorso.read_text(encoding="utf-8")) or []:
        data, fine = date.fromisoformat(str(n["data"])), date.fromisoformat(str(n["esercizio_chiuso"]))
        voci = []
        for v in n["voci"]:
            basso, alto, periodo = float(v["basso"]) * 1e6, float(v["alto"]) * 1e6, str(v["periodo"]).lower()
            if not 0 < basso <= alto:
                raise ValueError(f"guida di {n['ticker']}: forchetta {v['basso']}-{v['alto']} non valida")
            yahoo = periodo_yahoo(periodo, data, fine)
            if yahoo is None:
                raise ValueError(f"guida di {n['ticker']}: periodo «{periodo}» non riconosciuto")
            voci.append({"periodo": periodo, "yahoo": yahoo, "basso": basso, "alto": alto,
                         "avvertenza": v.get("avvertenza")})
        g = {"data": data.isoformat(), "fonte": n["nota"], "voci": voci}
        if n["ticker"] not in fuori or fuori[n["ticker"]]["data"] < g["data"]:
            fuori[n["ticker"]] = g
    return fuori


def leggi(config: Config) -> dict[str, dict]:
    """Ticker → guida più recente; a parità di data vince quella scritta a mano."""
    cartella = config.cartella_dati / CARTELLA
    try:
        guide = json.loads((cartella / "sec.json").read_text(encoding="utf-8")).get("titoli") or {}
    except (OSError, ValueError):
        guide = {}
    for t, g in _da_note(cartella / "note.yaml").items():
        if t not in guide or guide[t]["data"] <= g["data"]:
            guide[t] = g
    return guide


def in_markdown(guide: dict[str, dict], foto: dict[str, dict], oggi: date) -> str:
    out = [f"# Consenso dei ricavi contro la guida delle società ({oggi:%d/%m/%Y})", "",
           "Milioni di dollari. «Fuori» = oltre il 5% dal bordo della forchetta.", "",
           "| Titolo | Periodo | Guida | Consenso | Scarto dal bordo | Esito | Comunicato |",
           "|---|---|---:|---:|---:|---|---|"]
    senza = []
    for t in sorted(guide):
        righe = confronti(guide[t], foto.get(t) or {}, oggi)
        if not righe:
            senza.append(t)
        for c in righe:
            esito = "**fuori**" if c["fuori"] else "dentro" if not c["scarto_pct"] else "vicino"
            nota = f" ({c['avvertenza']})" if c.get("avvertenza") else ""
            out.append(f"| {t} | {c['periodo']} | {_it(c['basso'] / 1e6)}-{_it(c['alto'] / 1e6)} | {_it(c['consenso'] / 1e6)} | "
                       f"{_it(c['scarto_pct'], 1, True)}% | {esito}{nota} | {date.fromisoformat(c['data']):%d/%m/%Y} |")
    if senza:
        out += ["", f"Senza confronto (guida vecchia, periodo incerto o consenso mancante): {', '.join(senza)}."]
    return "\n".join(out) + "\n"


def _titolo(cik: int, oggi: date, prima: dict | None, http: Callable[[str], bytes]) -> dict | None:
    sub = json.loads(http(al.SEC_SUBMISSIONS.format(cik=cik)))
    depositi, fine = otto_k_risultati(sub, oggi), fine_esercizio(sub, oggi)
    if not depositi or fine is None:
        return None
    d = depositi[0]
    if prima and prima.get("accesso") == d["accesso"]:  # comunicato già letto: cambia solo il periodo
        url, voci = prima["fonte"], prima["voci"]
    else:
        nome = allegato_991(json.loads(http(al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file="index.json"))))
        if not nome:
            return None
        url = al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file=nome)
        voci = forchette(testo_semplice(http(url)))
    pubblicata = date.fromisoformat(d["data"])
    return {"data": d["data"], "accesso": d["accesso"], "fonte": url, "fine_esercizio": fine.isoformat(),
            "voci": [{**v, "yahoo": periodo_yahoo(v["periodo"], pubblicata, fine)} for v in voci]}


def raccogli(config: Config, oggi: date | None = None, titoli: list[str] | None = None,
             http: Callable[[str], bytes] | None = None) -> dict:
    """Legge dalla SEC la guida dei titoli USA di book, tesi e watchlist e scrive `sec.json`."""
    from .sec_correnti import http_sec

    http, oggi = http or http_sec, oggi or date.today()
    if titoli is None:
        u = al.universo(config)
        titoli = list(dict.fromkeys(u["book"] + u["tesi"] + [w["ticker"] for w in config.watchlist]))
    mappa = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(http(al.SEC_TICKERS)).values()}
    f = config.cartella_dati / CARTELLA / "sec.json"
    try:
        prima = json.loads(f.read_text(encoding="utf-8")).get("titoli") or {}
    except (OSError, ValueError):
        prima = {}
    letti, errori = {}, {}
    usa = [t for t in titoli if al.usa(t) and t in mappa]
    for t in usa:
        try:
            r = _titolo(mappa[t], oggi, prima.get(t), http)
        except Exception as e:  # noqa: BLE001 - un titolo illeggibile non ferma gli altri
            errori[t] = f"{type(e).__name__}: {e}"[:200]
            continue
        if r:
            letti[t] = r
    if usa and len(errori) == len(usa):  # l'ultimo file buono resta dov'è
        raise ValueError(f"nessuna guida letta ({len(errori)} errori, es. {next(iter(errori.values()))})")
    esito = {"data": oggi.isoformat(), "fonte": "SEC, allegato 99.1 degli 8-K con i conti", "titoli": letti,
             "errori": errori}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return esito
