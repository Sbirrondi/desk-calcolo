"""Vendite a grappolo degli insider: prova lunga sugli archivi trimestrali della SEC.

L'unico sensore con un indizio nella prima prova all'indietro (26 casi) va misurato su un campione vero prima di
diventare un segnale del brief. Gli archivi «Insider Transactions Data Sets» della SEC (un zip per trimestre, gratis)
hanno tutti i Form 4 con la **data di deposito**: niente ritardo stimato, niente sbirciate. Universo: S&P 500 di oggi
più l'universo del desk.

Per ogni combinazione di soglie (venditori distinti in 30 giorni, valore totale, vendite dentro piani 10b5-1 escluse o
no) il segnale nasce il giorno del deposito che fa scattare la soglia; un segnale per titolo ogni 30 giorni. Misura a
5, 20 e 60 sedute netto di SPY (verso: ribasso), per anno, e la coda dei falsi positivi (quanto sale il titolo quando
il segnale sbaglia). Esce in `dati/pagella/vendite_insider.md`.

Limiti: elenco S&P 500 di oggi (chi è uscito manca); prezzi Yahoo aggiustati; il flag 10b5-1 esiste nei moduli dal
2023, prima conta solo come «non dichiarato».
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import date, datetime, timedelta
from statistics import mean, median
from typing import Any, Callable, Iterable

PAGINE_ARCHIVIO = ("https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets",
                   "https://www.sec.gov/dera/data/form-345")
# Indirizzi di riserva se la pagina non elenca i file (il percorso è cambiato nel tempo: il primo giro del 14/12 ha
# avuto 404 su quello vecchio).
RISERVE = ("https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{nome}_form345.zip",
           "https://www.sec.gov/files/dera/data/form-345/{nome}_form345.zip",
           "https://www.sec.gov/files/structureddata/data/form-345-data-sets/{nome}_form345.zip")
ORIZZONTI = (5, 20, 60)
GRIGLIA_VENDITORI = (2, 3, 4, 5)
GRIGLIA_VALORE = (0, 1_000_000, 5_000_000)
FINESTRA = 30
PRESCELTA = {"venditori": 3, "valore": 0, "escludi_piani": True}  # la regola attiva oggi in `alternativi`


def _data(v: str) -> date | None:
    v = (v or "").strip()
    for formato in ("%d-%b-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(v.title() if "-" in v and v[3:6].isalpha() else v, formato).date()
        except ValueError:
            continue
    return None


def _vero(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "y", "yes")


def _tabella(z: zipfile.ZipFile, nome: str) -> Iterable[dict]:
    file = next(n for n in z.namelist() if n.upper().endswith(nome))
    with z.open(file) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t")


def leggi_trimestre(contenuto: bytes, simboli: set[str]) -> list[dict]:
    """Vendite sul mercato (codice S) dei Form 4 sui `simboli`, con data di deposito e flag 10b5-1."""
    z = zipfile.ZipFile(io.BytesIO(contenuto))
    depositi = {}
    for r in _tabella(z, "SUBMISSION.TSV"):
        simbolo = (r.get("ISSUERTRADINGSYMBOL") or "").strip().upper().replace(".", "-")
        if simbolo in simboli and (r.get("DOCUMENT_TYPE") or "").strip() in ("4", "4/A"):
            depositi[r["ACCESSION_NUMBER"]] = {"ticker": simbolo, "deposito": _data(r.get("FILING_DATE", "")),
                                               "piano": _vero(r.get("AFF10B5ONE", ""))}
    proprietari: dict[str, str] = {}
    for r in _tabella(z, "REPORTINGOWNER.TSV"):
        if r["ACCESSION_NUMBER"] in depositi:
            proprietari.setdefault(r["ACCESSION_NUMBER"], r.get("RPTOWNERCIK") or r.get("RPTOWNERNAME") or "")
    vendite = []
    for r in _tabella(z, "NONDERIV_TRANS.TSV"):
        d = depositi.get(r["ACCESSION_NUMBER"])
        if not d or (r.get("TRANS_CODE") or "").strip() != "S" or d["deposito"] is None:
            continue
        try:
            valore = float(r.get("TRANS_SHARES") or 0) * float(r.get("TRANS_PRICEPERSHARE") or 0)
        except ValueError:
            valore = 0.0
        vendite.append({"ticker": d["ticker"], "deposito": d["deposito"], "piano": d["piano"],
                        "insider": proprietari.get(r["ACCESSION_NUMBER"], r["ACCESSION_NUMBER"]),
                        "valore_usd": valore})
    return vendite


def segnali(vendite: list[dict], venditori: int, valore: float, escludi_piani: bool) -> list[dict]:
    """Il giorno di deposito in cui la finestra di 30 giorni raggiunge le soglie; uno per titolo ogni 30 giorni."""
    per_titolo: dict[str, list[dict]] = {}
    for v in vendite:
        if escludi_piani and v["piano"]:
            continue
        per_titolo.setdefault(v["ticker"], []).append(v)
    uscita = []
    for ticker, righe in per_titolo.items():
        righe.sort(key=lambda v: v["deposito"])
        ultimo, inizio = None, 0
        for i, v in enumerate(righe):
            giorno = v["deposito"]
            while (giorno - righe[inizio]["deposito"]).days >= FINESTRA:
                inizio += 1
            if ultimo and (giorno - ultimo).days < FINESTRA:
                continue
            finestra = righe[inizio: i + 1]
            if len({x["insider"] for x in finestra}) >= venditori and sum(x["valore_usd"] for x in finestra) >= valore:
                uscita.append({"giorno": giorno, "ticker": ticker})
                ultimo = giorno
    return uscita


def _avanti(serie: dict[date, float], giorni: list[date], giorno: date, h: int) -> float | None:
    """Rendimento da chiusura del giorno dopo il deposito (il deposito arriva spesso a mercato chiuso)."""
    from bisect import bisect_right

    i = bisect_right(giorni, giorno)
    if i + h >= len(giorni):
        return None
    a, b = serie.get(giorni[i]), serie.get(giorni[i + h])
    return b / a - 1 if a and b else None


def misura(eventi: list[dict], prezzi: dict[str, dict[date, float]], riferimento: str = "SPY") -> dict[str, Any]:
    spy = prezzi.get(riferimento) or {}
    giorni = sorted(spy)
    uscita: dict[str, Any] = {"segnali": len(eventi)}
    for h in ORIZZONTI:
        netti, per_anno = [], {}
        for e in eventi:
            serie = prezzi.get(e["ticker"])
            if not serie:
                continue
            r, rif = _avanti(serie, giorni, e["giorno"], h), _avanti(spy, giorni, e["giorno"], h)
            if r is None or rif is None:
                continue
            x = -(r - rif)  # verso ribassista: positivo = il segnale ha avuto ragione
            netti.append(x)
            per_anno.setdefault(e["giorno"].year, []).append(x)
        sbagliati = sorted(-x for x in netti if x <= 0)
        uscita[f"{h}g"] = {
            "chiusi": len(netti),
            "indovinati_pct": round(100 * sum(x > 0 for x in netti) / len(netti)) if netti else None,
            "medio_pct": round(100 * mean(netti), 2) if netti else None,
            "mediano_pct": round(100 * median(netti), 2) if netti else None,
            "per_anno": {a: {"n": len(v), "medio_pct": round(100 * mean(v), 2)} for a, v in sorted(per_anno.items())},
            "falsi_mediana_pct": round(100 * median(sbagliati), 2) if sbagliati else None,
            "falsi_peggiore_pct": round(100 * sbagliati[-1], 1) if sbagliati else None,
        }
    return uscita


def griglia(vendite: list[dict], prezzi: dict[str, dict[date, float]]) -> list[dict]:
    righe = []
    for escludi in (True, False):
        for n in GRIGLIA_VENDITORI:
            for valore in GRIGLIA_VALORE:
                m = misura(segnali(vendite, n, valore, escludi), prezzi)
                righe.append({"venditori": n, "valore": valore, "escludi_piani": escludi, **m})
    return righe


def collegamenti(html: str) -> dict[str, str]:
    """Dalla pagina della SEC: trimestre (es. 2025q3) -> indirizzo del zip."""
    import re

    uscita = {}
    for href in re.findall(r'href="([^"]*?(\d{4}q[1-4])_form345\.zip)"', html, flags=re.I):
        url, nome = href
        uscita[nome.lower()] = url if url.startswith("http") else "https://www.sec.gov" + url
    return uscita


def trimestri(oggi: date, quanti: int = 13) -> list[tuple[int, int]]:
    anno, trim = oggi.year, (oggi.month - 1) // 3  # l'ultimo trimestre chiuso
    if trim == 0:
        anno, trim = anno - 1, 4
    uscita = []
    for _ in range(quanti):
        uscita.append((anno, trim))
        anno, trim = (anno - 1, 4) if trim == 1 else (anno, trim - 1)
    return uscita


def _num(v: float | None, segno: bool = True) -> str:
    if v is None:
        return "–"
    return (f"{v:+.2f}" if segno else f"{v:.0f}").replace(".", ",")


def _pct(c: dict) -> str:
    return "–" if c["indovinati_pct"] is None else f"{c['indovinati_pct']}%"


def in_markdown(oggi: date, righe: list[dict], n_vendite: int, letti: list[str], errori: dict) -> str:
    r = [f"## Vendite a grappolo degli insider: prova lunga (al {oggi.isoformat()})", "",
         f"Archivi SEC dei Form 4 ({', '.join(letti) or 'nessuno'}), {n_vendite} vendite sul mercato su S&P 500 e "
         "universo del desk. Segnale il giorno di deposito, rendimento dal giorno dopo, netto di SPY, verso ribassista "
         "(positivo = il titolo ha fatto peggio di SPY). «Falsi» = quanto ha battuto SPY quando il segnale ha sbagliato.",
         "", "| Venditori | Valore min | Piani 10b5-1 | Segnali | 5 sedute: ind., medio | 20 sedute: ind., medio, "
         "mediano | 60 sedute: ind., medio | Falsi a 20: mediana, peggiore |", "|---:|---:|---|---:|---|---|---|---|"]
    for x in righe:
        a, b, c = x["5g"], x["20g"], x["60g"]
        marca = " **(regola attiva)**" if (x["venditori"], x["valore"], x["escludi_piani"]) == tuple(PRESCELTA.values()) else ""
        r.append(f"| {x['venditori']}{marca} | {x['valore'] / 1e6:g} mln $ | {'esclusi' if x['escludi_piani'] else 'inclusi'} "
                 f"| {x['segnali']} | {_pct(a)}, {_num(a['medio_pct'])}% "
                 f"| {_pct(b)}, {_num(b['medio_pct'])}%, {_num(b['mediano_pct'])}% "
                 f"| {_pct(c)}, {_num(c['medio_pct'])}% "
                 f"| {_num(b['falsi_mediana_pct'])}%, {_num(b['falsi_peggiore_pct'])}% |")
    attiva = next((x for x in righe if (x["venditori"], x["valore"], x["escludi_piani"]) == tuple(PRESCELTA.values())), None)
    if attiva:
        r += ["", "Regola attiva, per anno (20 sedute, medio a favore):"]
        r += [f"- {a}: {v['n']} casi, {_num(v['medio_pct'])}%" for a, v in attiva["20g"]["per_anno"].items()]
    if errori:
        r += ["", "Non letti: " + "; ".join(f"{k}: {v}" for k, v in errori.items())]
    return "\n".join(r) + "\n"


def esegui(config, oggi: date | None = None, http: Callable[[str], bytes] | None = None,
           prezzi: dict | None = None) -> str:
    from . import alternativi as alt
    from . import ampiezza as am
    from .pagella_sensori import prezzi_yahoo

    oggi = oggi or date.today()
    http = http or (lambda u: alt._sec(u, limite=200_000_000))
    simboli = set(alt.universo(config)["usa"])
    try:
        simboli |= set(am._elenco())
    except Exception:  # noqa: BLE001
        pass
    vendite, letti, errori = [], [], {}
    elenco: dict[str, str] = {}
    for pagina in PAGINE_ARCHIVIO:
        try:
            elenco.update(collegamenti(http(pagina).decode("utf-8", "replace")))
        except Exception as e:  # noqa: BLE001
            errori[pagina.rsplit("/", 1)[-1]] = f"{type(e).__name__}: {e}"[:120]
    for anno, trim in trimestri(oggi):
        nome = f"{anno}q{trim}"
        candidati = ([elenco[nome]] if nome in elenco else []) + [r.format(nome=nome) for r in RISERVE]
        for url in candidati:
            try:
                vendite += leggi_trimestre(http(url), simboli)
                letti.append(nome)
                errori.pop(nome, None)
                break
            except Exception as e:  # noqa: BLE001
                errori[nome] = f"{type(e).__name__}: {e}"[:120]
    if prezzi is None:
        inizio = min((v["deposito"] for v in vendite), default=oggi) - timedelta(days=10)
        prezzi = prezzi_yahoo(sorted({v["ticker"] for v in vendite} | {"SPY"}), inizio)
    righe = griglia(vendite, prezzi)
    testo = in_markdown(oggi, righe, len(vendite), sorted(letti), errori)
    cartella = config.cartella_dati / "pagella"
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "vendite_insider.md").write_text(testo, encoding="utf-8")
    (cartella / "vendite_insider.json").write_text(json.dumps({"data": oggi.isoformat(), "griglia": righe,
                                                               "errori": errori}, ensure_ascii=False, indent=1,
                                                              default=str), encoding="utf-8")
    return testo
