"""Posizionamento CFTC su indici, VIX, Treasury, dollaro e bitcoin (B-120).

Stesso rapporto e stesse regole dell'agente FX (`desk/agente_fx.py`): CFTC Traders in Financial Futures, posizione
netta dei fondi a leva e dei gestori in % dell'open interest, percentile sulle ultime `settimane` (tre anni),
affollato oltre il `percentile_affollato` (o sotto 100 meno quello), variazione sulla settimana prima.

Avvertenza sui Treasury: i fondi a leva sono corti per costruzione (basis trade contro i titoli a pronti), per questo
conta il percentile sulla loro storia, non il segno; accanto si legge il netto dei gestori.

Due metà, come lo short interest: nel repo pubblico `desk cftc-mercati --pubblica` scarica dalla CFTC e salva il
calcolo in `dati/cftc/mercati.json` (nessun dato privato: sono mercati); nel privato `desk cftc-mercati` lo legge da
raw.githubusercontent.com (il container non raggiunge la CFTC) e scrive `dati/cftc_mercati/` con la riga del brief.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

CFTC_API = ("https://publicreporting.cftc.gov/resource/gpe5-46if.json?cftc_contract_market_code={codice}"
            "&$order=report_date_as_yyyy_mm_dd%20DESC&$limit={n}")
URL_PUBBLICO = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/dati/cftc/mercati.json"
CARTELLA_PUBBLICA = Path("dati") / "cftc"
# codici verificati sul rapporto TFF del 16/12/2026
CONTRATTI = [
    ("ES", "13874A", "S&P 500 (E-mini)", "indici"), ("NQ", "209742", "Nasdaq 100 (E-mini)", "indici"),
    ("RTY", "239742", "Russell 2000 (E-mini)", "indici"), ("VX", "1170E1", "VIX", "volatilità"),
    ("ZT", "042601", "Treasury 2 anni", "Treasury"), ("ZF", "044601", "Treasury 5 anni", "Treasury"),
    ("ZN", "043602", "Treasury 10 anni", "Treasury"), ("TN", "043607", "Treasury 10 anni ultra", "Treasury"),
    ("ZB", "020601", "Treasury 30 anni", "Treasury"), ("UB", "020604", "Treasury 30 anni ultra", "Treasury"),
    ("DX", "098662", "Dollaro (DXY)", "valute"), ("BTC", "133741", "Bitcoin (CME)", "crypto"),
]
PREDEFINITI = {"settimane": 156, "percentile_affollato": 90}


def calcola(settimane: dict[str, list[dict]], p: dict | None = None) -> dict[str, Any]:
    """`settimane` {sigla: righe di `agente_fx.leggi_cftc`} → posizionamento per contratto, anche dei gestori."""
    from .cftc_tff import percentile, posizionamento
    p = {**PREDEFINITI, **(p or {})}
    pfx = {"settimane_cftc": int(p["settimane"]), "percentile_affollato": int(p["percentile_affollato"])}
    contratti = []
    for sigla, codice, nome, gruppo in CONTRATTI:
        s = settimane.get(sigla) or []
        pos = posizionamento(s, pfx)
        if pos is None:
            continue
        storia = s[-pfx["settimane_cftc"]:]
        gestori = [x["gestori_netto"] / x["oi"] * 100 for x in storia]
        pos.update({"sigla": sigla, "codice": codice, "nome": nome, "gruppo": gruppo,
                    "gestori_pct_oi": round(gestori[-1], 1), "gestori_percentile": percentile(gestori, gestori[-1])})
        contratti.append(pos)
    giorni = [c["giorno"] for c in contratti]
    return {"rapporto": max(giorni) if giorni else None, "contratti": contratti,
            "affollati": [c["sigla"] for c in contratti if c["affollato"]]}


def righe_brief(e: dict, massimo: int = 2) -> list[str]:
    uscita = []
    for c in [c for c in e.get("contratti") or [] if c.get("affollato")][:massimo]:
        uscita.append(f"**CFTC {c['nome']}**: fondi a leva {c['affollato']} affollati ({_n(c['leva_pct_oi'])}% "
                      f"dell'OI, {c['percentile']}° percentile su {c['settimane']} settimane, "
                      f"{_n(c['var_settimana_pp'])} pp nella settimana; gestori {_n(c['gestori_pct_oi'])}%), "
                      f"rapporto del {c['giorno']}.")
    return uscita


def _n(x: float) -> str:
    return f"{x:+.1f}".replace(".", ",")


def in_markdown(e: dict) -> str:
    r = [f"# Posizionamento CFTC su indici, Treasury e altri futures (rapporto del {e.get('rapporto') or 'n.d.'})", "",
         "Fondi a leva e gestori in % dell'open interest (CFTC Traders in Financial Futures); percentile su tre "
         "anni, affollato oltre il 90° o sotto il 10°. Sui Treasury i fondi a leva sono corti per il basis trade: "
         "conta il percentile, non il segno.", "",
         "| Contratto | Fondi a leva | Percentile | Settimana | Gestori | Percentile gestori | Affollato |",
         "|---|---|---|---|---|---|---|"]
    for c in e.get("contratti") or []:
        r.append(f"| {c['nome']} | {_n(c['leva_pct_oi'])}% | {c['percentile']}° | {_n(c['var_settimana_pp'])} pp | "
                 f"{_n(c['gestori_pct_oi'])}% | {c['gestori_percentile']}° | {c['affollato'] or '–'} |")
    if e.get("errore"):
        r += ["", f"Non letto: {e['errore']}"]
    return "\n".join(r) + "\n"


def aggiorna_pubblico(http: Callable[[str], bytes], radice: Path = Path("."), p: dict | None = None) -> Path:
    """Nel repo pubblico: scarica i 12 contratti dalla CFTC e salva il calcolo (nessun elenco privato)."""
    from .cftc_tff import leggi_cftc
    p = {**PREDEFINITI, **(p or {})}
    settimane, errori = {}, {}
    for sigla, codice, _, _ in CONTRATTI:
        try:
            settimane[sigla] = leggi_cftc(json.loads(http(CFTC_API.format(codice=codice, n=int(p["settimane"]) + 2))))
        except Exception as e:  # noqa: BLE001
            errori[sigla] = f"{type(e).__name__}: {e}"[:200]
    esito = {**calcola(settimane, p), "errori": errori,
             "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    cartella = radice / CARTELLA_PUBBLICA
    cartella.mkdir(parents=True, exist_ok=True)
    f = cartella / "mercati.json"
    f.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return f


def http_cftc(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "desk-calcolo (github.com/Sbirrondi/desk-calcolo)"}),
                 timeout=60) as r:
        return r.read()


def raccogli(config, http: Callable[[str], bytes] = http_cftc, scrivi: bool = True) -> dict:
    """Nel privato: legge il calcolo dal repo pubblico, scrive `dati/cftc_mercati/` con le righe del brief."""
    try:
        e = json.loads(http(URL_PUBBLICO))
        e["errore"] = None
    except Exception as x:  # noqa: BLE001
        e = {"rapporto": None, "contratti": [], "affollati": [], "errore": f"{type(x).__name__}: {x}"[:200]}
    e["data"] = date.today().isoformat()
    e["righe_brief"] = righe_brief(e)
    if scrivi and not e["errore"]:
        cartella = config.cartella_dati / "cftc_mercati"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.json").write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(e), encoding="utf-8")
    return e
