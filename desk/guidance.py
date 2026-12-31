"""B-108. Guidance numerica dalle trimestrali del book e delle tesi USA.

Fonte gratuita: l'allegato 99.1 (il comunicato dei conti) degli 8-K con voce 2.02 sulla SEC. Si leggono solo le
frasi di guidance (outlook, expects, guidance...), così i numeri del trimestre appena chiuso non vengono scambiati
per previsioni. Per ricavi, margine lordo e utile per azione si tiene la forchetta (bassa e alta) e il periodo, e
si confronta con la guidance precedente dello stesso periodo: alzata, abbassata o confermata (scarto del punto
medio entro lo 0,5%). La SEC è bloccata dal container: la parte di rete gira nelle Actions.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

from .config import Config

__all__ = ["testo_semplice", "estrai", "confronta", "otto_k_risultati", "allegato_991", "aggiorna_storico",
           "in_markdown", "raccogli"]

def testo_semplice(dati: bytes | str) -> str:
    """Testo di un prospetto HTML senza tag e con gli spazi compattati."""
    t = dati.decode("utf-8", "replace") if isinstance(dati, bytes) else dati
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


TOLLERANZA = 0.005
_GUIDA = re.compile(r"\b(expects?|expected|outlook|guidance|anticipates?|forecasts?|projects?|now sees|sees|"
                    r"reaffirm\w*|rais\w+ (?:its|the) \w+|lower\w* (?:its|the) \w+)\b", re.I)
# un risultato già ottenuto misurato contro la guida («up 97%, above our guidance») non è una previsione
_CONSUNTIVO = re.compile(r"\b(?:above|ahead of|below|exceed\w*|beat|surpass\w*|within|in line with|(?:high|low|top|upper|lower|mid\w*) "
                         r"(?:end|half|point) of)\b[^.;]{0,40}\b(?:guidance|outlook|expectations?|forecast)\b", re.I)
_PREVEDE = re.compile(r"\b(?:expects?|anticipates?|forecasts? (?!range)|projects?|now sees|rais\w+ (?:its|the|our)|we see)\b", re.I)
_TRA = r"(?:to|and|-|–|—|through)"
_SCALA = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "m": 1e6, "b": 1e9, "bn": 1e9, None: 1.0, "": 1.0}
_RICAVI = re.compile(rf"(?:revenue|revenues|net sales|total sales)\b[^.;]{{0,140}}?\$\s?([\d,]+(?:\.\d+)?)\s*"
                     rf"(thousand|million|billion|bn|m|b)?\b(?:\s*{_TRA}\s*\$?\s?([\d,]+(?:\.\d+)?)\s*"
                     rf"(thousand|million|billion|bn|m|b)?\b)?", re.I)
_MARGINE = re.compile(rf"gross margins?\b[^.;]{{0,100}}?(\d+(?:\.\d+)?)\s?%(?:\s*{_TRA}\s*(\d+(?:\.\d+)?)\s?%)?", re.I)
_EPS = re.compile(rf"(?:earnings|income|loss) per (?:diluted |basic )?share|\bEPS\b", re.I)
_EPS_NUM = re.compile(rf"\(?\$\s?(\(?-?\d+(?:\.\d+)?\)?)\)?(?:\s*{_TRA}\s*\(?\$?\s?(\(?-?\d+(?:\.\d+)?\)?)\)?)?")
_PERIODI = (r"((?:first|second|third|fourth|1st|2nd|3rd|4th) quarter(?: of)?(?: (?:fiscal )?(?:year )?"
            r"\d{4})?|(?:full|fiscal)[ -]year(?: \d{4})?|fiscal (?:year )?\d{4}|(?:calendar )?year \d{4}|"
            r"q[1-4](?: \d{4})?)")
_PERIODO = re.compile(r"(?:for (?:the )?)" + _PERIODI, re.I)
_PERIODO_NUDO = re.compile(r"\b(?:expects?|anticipates?|forecasts?|outlook)\b[^.;]{0,25}?\b" + _PERIODI, re.I)
_PASSATO = re.compile(r"\b(?:was|were|grew|rose|fell|increased|decreased|declined|totall?ed|reached|came in|delivered|reported)\b", re.I)


def _num(x: str) -> float:
    x = x.replace(",", "")
    negativo = x.startswith("(") or x.startswith("-")
    v = float(x.strip("()-"))
    return -v if negativo else v


_TABELLA = re.compile(r"(?:business outlook|guidance for the|outlook for the)[^.]{0,80}?(?:quarter|year)[^:]{0,60}:?",
                      re.I)
_PIU_MENO = re.compile(r"^,?\s*(?:±|\+/-|plus (?:or|and) minus)\s*\$?\s?([\d,]+(?:\.\d+)?)\s*(thousand|million|billion|bn|m|b)?\b"
                       r"\s*(%|basis points|bps)?", re.I)


def _frasi(testo: str) -> list[tuple[str, bool]]:
    """Frasi di guidance; in più il blocco dopo «Business Outlook» o «guidance for the …», dove molte società mettono
    una tabella (ricavi, margine, utile per azione con ±): il secondo valore dice se è una tabella."""
    fuori = [(f, False) for f in re.split(r"(?<=[.;])\s+(?=[A-Z(])", testo)
             if _GUIDA.search(f) and not (_CONSUNTIVO.search(f) and not _PREVEDE.search(f))]
    for m in _TABELLA.finditer(testo):
        fuori.insert(0, (testo[m.start():m.end() + 900], True))  # niente spazio in mezzo: spezzava «million»
    return fuori


def _forchetta_pm(centro: float, resto: str, scala: float) -> tuple[float, float] | None:
    m = _PIU_MENO.match(resto)
    if not m:
        return None
    if m.group(3) == "%" and scala > 1:  # «$130 billion, plus or minus 3%» è il 3% di 130 miliardi, non 3 miliardi
        d = abs(centro) * _num(m.group(1)) / 100
        return centro - d, centro + d
    if (m.group(3) or "").lower() in ("basis points", "bps"):
        d = _num(m.group(1)) / 100
        return centro - d, centro + d
    d = _num(m.group(1)) * (_SCALA[(m.group(2) or "").lower() or None] if m.group(2) else scala)
    return centro - d, centro + d


def _periodo(frase: str) -> str | None:
    m = _PERIODO.search(frase) or _PERIODO_NUDO.search(frase)  # «we expect fourth quarter 2026 revenue»
    return re.sub(r"\s+", " ", m.group(1)).lower() if m else None


def _primo(rx: re.Pattern, frase: str) -> re.Match | None:
    """Il primo numero che non sia un risultato già ottenuto («revenues were $127.6 billion»)."""
    return next((m for m in rx.finditer(frase) if not _PASSATO.search(m.group(0))), None)


def estrai(testo: str) -> dict[str, dict]:
    """Prima forchetta trovata per ricavi, margine lordo e utile per azione nelle frasi di guidance."""
    voci: dict[str, dict] = {}
    periodo_prec = None
    del_gruppo = False  # i ricavi totali valgono più di quelli di un settore, anche se arrivano dopo
    for frase, tabella in _frasi(testo):
        periodo = _periodo(frase) or periodo_prec
        periodo_prec = periodo
        # in tabella la prima colonna è GAAP; nelle frasi conta se la frase dice non GAAP o rettificato
        non_gaap = False if tabella else bool(re.search(r"non-gaap|adjusted", frase, re.I))
        m = _primo(_RICAVI, frase)
        totale = bool(m and re.search(r"\b(?:total|consolidated)\s+(?:net\s+)?$", frase[:m.start()], re.I))
        if m and ("ricavi" not in voci or (totale and not del_gruppo)):
            del_gruppo = totale
            scala_alta = _SCALA[(m.group(4) or m.group(2) or "").lower() or None]
            scala_bassa = _SCALA[(m.group(2) or m.group(4) or "").lower() or None]
            basso = _num(m.group(1)) * scala_bassa
            alto = _num(m.group(3)) * scala_alta if m.group(3) else basso
            if not m.group(3) and (pm := _forchetta_pm(basso, frase[m.end():], scala_bassa)):
                basso, alto = pm
            voci["ricavi"] = {"basso": basso, "alto": alto, "unita": "USD", "periodo": periodo,
                              "non_gaap": False, "frase": frase[:300]}
        if "margine_lordo" not in voci and (m := _primo(_MARGINE, frase)):
            basso = alto = float(m.group(1))
            if m.group(2):
                alto = float(m.group(2))
            elif pm := _forchetta_pm(basso, frase[m.end():], 1.0):
                basso, alto = pm
            voci["margine_lordo"] = {"basso": basso, "alto": alto, "unita": "%", "periodo": periodo,
                                     "non_gaap": not tabella and bool(re.search(r"non-gaap[^.;]{0,20}gross", frase,
                                                                                re.I)),
                                     "frase": frase[:300]}
        if "eps" not in voci and (k := _EPS.search(frase)):
            m = _EPS_NUM.search(frase, k.end())
            if m and m.start() - k.end() < 60:
                basso = alto = _num(m.group(1))
                if m.group(2):
                    alto = _num(m.group(2))
                elif pm := _forchetta_pm(basso, frase[m.end():], 1.0):
                    basso, alto = pm
                voci["eps"] = {"basso": basso, "alto": alto, "unita": "USD", "periodo": periodo,
                               "non_gaap": non_gaap, "frase": frase[:300]}
    return voci


def _medio(v: dict) -> float:
    return (v["basso"] + v["alto"]) / 2


def confronta(nuova: dict[str, dict], vecchia: dict[str, dict] | None) -> dict[str, str]:
    esito = {}
    for k, v in nuova.items():
        w = (vecchia or {}).get(k)
        if not w:
            esito[k] = "nuova"
        elif not v.get("periodo") and not w.get("periodo"):
            esito[k] = "periodo non letto"  # due trimestri diversi sembrerebbero una guida alzata
        elif (v.get("periodo") or "") != (w.get("periodo") or "") or v.get("non_gaap") != w.get("non_gaap"):
            esito[k] = "nuovo periodo"
        else:
            a, b = _medio(v), _medio(w)
            scarto = (a - b) / abs(b) if b else (a - b)
            esito[k] = "confermata" if abs(scarto) <= TOLLERANZA else ("alzata" if scarto > 0 else "abbassata")
    return esito


def otto_k_risultati(submissions: dict, oggi: date, giorni: int = 120) -> list[dict]:
    """8-K con voce 2.02 (risultati) degli ultimi `giorni`, dal più recente."""
    r = (submissions.get("filings") or {}).get("recent") or {}
    limite = (oggi - timedelta(days=giorni)).isoformat()
    righe = []
    for forma, acc, data, voci, doc in zip(r.get("form", []), r.get("accessionNumber", []), r.get("filingDate", []),
                                           r.get("items", []), r.get("primaryDocument", [])):
        if forma in ("8-K", "8-K/A") and "2.02" in (voci or "") and data >= limite:
            righe.append({"forma": forma, "accesso": acc.replace("-", ""), "data": data, "documento": doc})
    return sorted(righe, key=lambda x: x["data"], reverse=True)


def allegato_991(indice: dict) -> str | None:
    nomi = [x.get("name", "") for x in (indice.get("directory") or {}).get("item", [])]
    for regola in (r"ex-?99[-_.]?0?1\b|ex991|dex991", r"ex-?99"):
        for n in nomi:
            if re.search(regola, n, re.I) and n.lower().endswith((".htm", ".html", ".txt")):
                return n
    return None


def aggiorna_storico(file: Path, ticker: str, nuova: dict, precedente: dict | None = None) -> dict:
    """Aggiunge la guidance allo storico del titolo (una volta per comunicato) e la confronta con la precedente."""
    storico = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
    gia = next((x for x in storico if x.get("url") == nuova.get("url")), None)
    if precedente is None:
        prima = [x for x in storico if x["data"] < nuova["data"]]
        precedente = prima[-1] if prima else None
    riga = {"ticker": ticker, **nuova, "precedente": precedente["data"] if precedente else None,
            "confronto": confronta(nuova["voci"], precedente["voci"] if precedente else None)}
    if not gia:
        storico.append({k: nuova[k] for k in ("data", "url", "voci")})
        storico.sort(key=lambda x: x["data"])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(storico, ensure_ascii=False, indent=1), encoding="utf-8")
    return riga


def _forchetta(v: dict) -> str:
    def f(x):
        if v["unita"] == "%":
            return f"{x:g}%".replace(".", ",")
        if abs(x) >= 1e6:
            return f"{x / 1e6:,.0f} M$".replace(",", ".")
        return f"{x:.2f} $".replace(".", ",")
    return f(v["basso"]) if v["basso"] == v["alto"] else f"{f(v['basso'])} – {f(v['alto'])}"


NOMI = {"ricavi": "Ricavi", "margine_lordo": "Margine lordo", "eps": "Utile per azione"}


def in_markdown(righe: list[dict], oggi: date) -> str:
    r = [f"# Guidance dalle trimestrali ({oggi.strftime('%d/%m/%Y')})", "",
         "Fonte: allegato 99.1 degli 8-K 2.02 sulla SEC (solo le frasi di guidance). Confronto con la guidance "
         "precedente dello stesso periodo.", "",
         "| Titolo | Deposito | Voce | Periodo | Forchetta | Contro la precedente |", "|---|---|---|---|---|---|"]
    for x in righe:
        if not x.get("voci"):
            r.append(f"| {x['ticker']} | {x.get('data', '–')} | – | – | nessuna guidance numerica | – |")
            continue
        for k, v in x["voci"].items():
            tipo = " (non GAAP)" if v.get("non_gaap") else ""
            r.append(f"| {x['ticker']} | [{x['data']}]({x['url']}) | {NOMI[k]}{tipo} | {v.get('periodo') or '–'} | "
                     f"{_forchetta(v)} | {x['confronto'].get(k, '–')} |")
    return "\n".join(r) + "\n"


def raccogli(config: Config, oggi: date | None = None, http: Callable[[str], bytes] | None = None,
             scrivi: bool = True) -> str:  # pragma: no cover - rete
    from . import alternativi as al

    http = http or al._sec
    oggi = oggi or date.today()
    u = al.universo(config)
    titoli = [t for t in dict.fromkeys(u["book"] + u["tesi"]) if al.usa(t)]
    mappa = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(http(al.SEC_TICKERS)).values()}
    cartella = config.cartella_dati / "guidance"
    righe: list[dict[str, Any]] = []
    for t in titoli:
        cik = mappa.get(t.replace("-", "."), mappa.get(t))
        if cik is None:
            continue
        try:
            depositi = otto_k_risultati(json.loads(http(al.SEC_SUBMISSIONS.format(cik=cik))), oggi)
            if not depositi:
                continue
            d = depositi[0]
            indice = json.loads(http(al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file="index.json")))
            nome = allegato_991(indice)
            if not nome:
                continue
            url = al.SEC_ARCHIVIO.format(cik=cik, accesso=d["accesso"], file=nome)
            voci = estrai(testo_semplice(http(url)))
            righe.append(aggiorna_storico(cartella / f"{t}.json", t, {"data": d["data"], "url": url, "voci": voci}))
        except Exception:  # noqa: BLE001 - un titolo illeggibile non ferma gli altri
            continue
    md = in_markdown(righe, oggi)
    if scrivi:
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.md").write_text(md, encoding="utf-8")
    return md
