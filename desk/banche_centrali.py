"""Sensore sulle riunioni delle banche centrali: BCE per ora.

- **probabilità implicite**: mercati Polymarket sulla BCE (API pubblica, gratis), letti per titolo dell'evento
  («ECB», «European Central Bank», «Lagarde»); i futures sull'€STR non hanno una fonte gratuita affidabile;
- **reazione storica** delle banche europee (ETF STOXX Europe 600 Banks, EXV1.DE), dell'euro (EURUSD) e
  dell'Euro Stoxx 50 nel giorno della decisione (chiusura su chiusura, l'annuncio è alle 14:15 CET) e il giorno dopo,
  contro il movimento tipico degli altri giorni: «moltiplicatore» = mediana dei movimenti assoluti nel giorno della
  BCE / mediana degli altri giorni.

Le date sono quelle ufficiali della BCE (riunioni di politica monetaria, giorno dell'annuncio), lette dallo stesso
calendario dell'agente macro: `config/banche_centrali.yaml`, chiave `bce` (`storiche` + `date`). Esce in
`dati/banche_centrali/`.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any, Callable

from . import alternativi as alt
from .config import Config

STRUMENTI = {"EXV1.DE": "banche europee (STOXX 600 Banks)", "EURUSD=X": "euro/dollaro", "^STOXX50E": "Euro Stoxx 50"}
PAROLE = ("ecb", "european central bank", "lagarde")
POLYMARKET_RICERCA = ("https://gamma-api.polymarket.com/events?closed=false&tag_slug={tag}&limit=100",)
TAG = ("ecb", "economy", "fed", "eu")


def date_bce(radice: Path) -> list[date]:
    """Tutte le riunioni BCE (passate e future) dal calendario unico `config/banche_centrali.yaml`."""
    from .agente_macro import carica_calendario

    return (carica_calendario(radice).get("bce") or {}).get("date") or []


def prossima(oggi: date, date_: list[date]) -> date | None:
    return next((d for d in date_ if d >= oggi), None)


def reazione(serie: dict[date, float], date_evento: list[date]) -> dict[str, Any]:
    """Movimenti % nel giorno della decisione e il giorno dopo, contro gli altri giorni."""
    giorni = sorted(serie)
    rend = {giorni[i]: 100 * (serie[giorni[i]] / serie[giorni[i - 1]] - 1) for i in range(1, len(giorni))}
    eventi = set(date_evento)
    giorno, dopo = [], []
    for i, g in enumerate(giorni[1:], start=1):
        if g in eventi:
            giorno.append(rend[g])
            if i + 1 < len(giorni):
                dopo.append(rend[giorni[i + 1]])
    altri = [abs(v) for g, v in rend.items() if g not in eventi]
    if not giorno or not altri:
        return {"casi": len(giorno)}
    tipico = median(altri)
    return {"casi": len(giorno),
            "mediana_assoluta_giorno": round(median(abs(x) for x in giorno), 2),
            "mediana_assoluta_altri": round(tipico, 2),
            "moltiplicatore": round(median(abs(x) for x in giorno) / tipico, 2) if tipico else None,
            "su_pct": round(100 * sum(x > 0 for x in giorno) / len(giorno)),
            "peggiore": round(min(giorno), 2), "migliore": round(max(giorno), 2),
            "mediana_assoluta_dopo": round(median(abs(x) for x in dopo), 2) if dopo else None}


def mercati_bce(eventi: list[dict]) -> list[dict]:
    righe, visti = [], set()
    for ev in eventi:
        testo = (ev.get("title") or "").lower()
        if not any(p in testo for p in PAROLE):
            continue
        for r in alt.leggi_eventi_polymarket([ev], "bce", {"min_volume_24h_polymarket": 0}):
            if r["slug"] not in visti:
                visti.add(r["slug"])
                righe.append(r)
    return righe


RICERCA = "https://gamma-api.polymarket.com/public-search?q={q}&limit_per_type=50&events_status=active"


def scarica_polymarket(http: Callable[[str], Any] = alt._json_url) -> list[dict]:
    """Ricerca per testo (il primo giro del 14/12 non ha trovato mercati BCE tra i tag), poi i tag."""
    eventi = []
    for q in ("ECB", "European%20Central%20Bank"):
        try:
            risposta = http(RICERCA.format(q=q)) or {}
            eventi += risposta.get("events", []) if isinstance(risposta, dict) else []
        except Exception:  # noqa: BLE001
            continue
    for tag in TAG:
        try:
            eventi += http(POLYMARKET_RICERCA[0].format(tag=tag)) or []
        except Exception:  # noqa: BLE001
            continue
    return eventi


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True,
             prezzi: dict | None = None, eventi: list[dict] | None = None) -> dict:
    oggi = oggi or date.today()
    date_ = date_bce(config.radice)
    esito: dict[str, Any] = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "prossima_bce": (p := prossima(oggi, date_)) and p.isoformat(), "errori": {}}
    if not date_:
        esito["errori"]["calendario"] = "nessuna data BCE in config/banche_centrali.yaml"
    try:
        esito["polymarket"] = mercati_bce(eventi if eventi is not None else scarica_polymarket())
    except Exception as e:  # noqa: BLE001
        esito["polymarket"] = []
        esito["errori"]["polymarket"] = f"{type(e).__name__}: {e}"[:200]
    passate = [d for d in date_ if d < oggi]
    try:
        if not passate:
            raise ValueError("nessuna riunione BCE passata nel calendario")
        if prezzi is None:
            from .pagella_sensori import prezzi_yahoo
            prezzi = prezzi_yahoo(list(STRUMENTI), passate[0].replace(month=1, day=1))
        esito["reazione"] = {t: reazione(prezzi.get(t) or {}, passate) for t in STRUMENTI}
    except Exception as e:  # noqa: BLE001
        esito["reazione"] = {}
        esito["errori"]["prezzi"] = f"{type(e).__name__}: {e}"[:200]
    if scrivi:
        cartella = config.cartella_dati / "banche_centrali"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def _n(v, fmt="{:.2f}") -> str:
    return "–" if v is None else fmt.format(v).replace(".", ",")


def _migliaia(v: float) -> str:
    return f"{round(v):,}".replace(",", ".")


def in_markdown(e: dict) -> str:
    r = [f"# Banche centrali al {e['data']}", "", f"Prossima riunione BCE: **{e['prossima_bce'] or 'n.d.'}** "
         "(annuncio 14:15 CET, conferenza 14:45).", "", "## Probabilità implicite (Polymarket)"]
    r += [f"- {m['domanda']}: {round(100 * m['prob_si'])}% (volume 24h {_migliaia(m['volume_24h'])} $, "
          f"scadenza {m['scadenza']})" for m in e.get("polymarket", [])[:8]] \
        or ["- nessun mercato BCE aperto trovato su Polymarket"]
    r += ["", "## Reazione storica nel giorno della BCE (dal 2022)", "",
          "| Strumento | Riunioni | Mossa tipica BCE | Mossa tipica altri giorni | Moltiplicatore | In rialzo | "
          "Peggiore / migliore | Giorno dopo |", "|---|---:|---:|---:|---:|---:|---|---:|"]
    for t, x in (e.get("reazione") or {}).items():
        if not x.get("mediana_assoluta_giorno"):
            r.append(f"| {STRUMENTI[t]} | {x.get('casi', 0)} | – | – | – | – | – | – |")
            continue
        r.append(f"| {STRUMENTI[t]} | {x['casi']} | ±{_n(x['mediana_assoluta_giorno'])}% | ±{_n(x['mediana_assoluta_altri'])}% "
                 f"| {_n(x['moltiplicatore'])}× | {x['su_pct']}% | {_n(x['peggiore'], '{:+.2f}')}% / "
                 f"{_n(x['migliore'], '{:+.2f}')}% | ±{_n(x['mediana_assoluta_dopo'])}% |")
    if e.get("errori"):
        r += ["", "Fonti non disponibili: " + "; ".join(f"{k}: {v}" for k, v in e["errori"].items())]
    return "\n".join(r) + "\n"
