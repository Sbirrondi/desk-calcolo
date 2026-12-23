"""Pagella dei sensori: ogni segnale con un verso diventa una previsione misurata dopo 5 e 20 sedute.

Legge i segnali archiviati in `dati/alternativi/` e `dati/sentiment/`. Il verso è la lettura «ingenua» del segnale
(insider che comprano = rialzo, put anomale = ribasso...). Se un tipo indovina meno del 50% con molti casi, la pagella
lo dice: vuol dire che va letto al contrario o spento. Il prezzo d'ingresso è la chiusura del giorno del segnale (il
motore gira prima dell'apertura); il rendimento è anche al netto di SPY. Lo stesso segnale sullo stesso titolo conta una
volta ogni 5 giorni. Regole pure; i prezzi li scarica `prezzi_yahoo`.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .config import Config

VERSO: dict[str, int] = {
    "acquisti_a_grappolo": 1, "acquisto_rilevante": 1, "vendite_a_grappolo": -1,
    "flusso_anomalo_call": 1, "flusso_anomalo_put": -1,
    "notizie_tono_positivo": 1, "notizie_tono_negativo": -1,
    "reddit_menzioni_in_crescita": 1, "stocktwits_euforia": 1, "stocktwits_pessimismo": -1,
    "revisioni_stime_su": 1, "revisioni_stime_giu": -1, "etf_afflussi": 1, "etf_deflussi": -1,
    "rotazione_forte": 1, "rotazione_debole": -1,
    "crypto_surriscaldato": -1, "crypto_capitolazione": 1,
    "hashprice_in_salita": 1, "hashprice_in_calo": -1, "difficolta_in_salita": -1, "difficolta_in_calo": 1,
    "ampiezza_sana": 1, "ampiezza_debole": -1,
}
ORIZZONTI = (5, 20)
CARTELLE = ("alternativi", "sentiment", "crypto", "trimestrali", "ampiezza")


def verso(s: dict) -> int:
    if s.get("tipo") == "put_call_estremo":
        return 1 if (s.get("pc_volume") or 1) < 1 else -1
    return VERSO.get(s.get("tipo", ""), 0)


def segnali_archiviati(cartella_dati: Path) -> list[dict]:
    uscita, ultimo = [], {}
    file = sorted(f for c in CARTELLE for f in (cartella_dati / c).glob("????-??-??.json"))
    for f in sorted(file, key=lambda f: f.stem):
        try:
            segnali = json.loads(f.read_text(encoding="utf-8")).get("segnali", [])
        except (ValueError, OSError):
            continue
        giorno = date.fromisoformat(f.stem)
        for s in segnali:
            v = verso(s)
            if not s.get("ticker") or not v:
                continue
            chiave = (s["ticker"], s["tipo"])
            if chiave in ultimo and (giorno - ultimo[chiave]).days < 5:
                continue
            ultimo[chiave] = giorno
            uscita.append({"giorno": giorno, "ticker": s["ticker"], "tipo": s["tipo"], "verso": v,
                           "nel_book": bool(s.get("nel_book"))})
    return uscita


def _rendimento(serie: dict[date, float], giorno: date, sedute: int) -> float | None:
    date_ = sorted(d for d in serie if d >= giorno)
    if len(date_) <= sedute:
        return None
    return serie[date_[sedute]] / serie[date_[0]] - 1


def valuta(segnali: list[dict], prezzi: dict[str, dict[date, float]], riferimento: str = "SPY") -> dict[str, Any]:
    """Per tipo di segnale e orizzonte: casi chiusi, quota indovinata, rendimento medio a favore (netto di SPY)."""
    per_tipo: dict[str, dict] = {}
    for s in segnali:
        serie = prezzi.get(s["ticker"]) or {}
        riga = per_tipo.setdefault(s["tipo"], {"segnali": 0, **{h: [] for h in ORIZZONTI}})
        riga["segnali"] += 1
        for h in ORIZZONTI:
            r = _rendimento(serie, s["giorno"], h)
            if r is None:
                continue
            # un segnale sull'indice stesso (ampiezza) si misura in assoluto: netto di sé stesso sarebbe sempre zero
            rif = None if s["ticker"] == riferimento else _rendimento(prezzi.get(riferimento) or {}, s["giorno"], h)
            netto = r - rif if rif is not None else r
            riga[h].append(s["verso"] * netto)
    uscita = {}
    for tipo, riga in sorted(per_tipo.items()):
        uscita[tipo] = {"segnali": riga["segnali"]}
        for h in ORIZZONTI:
            v = riga[h]
            uscita[tipo][f"{h}g"] = {"chiusi": len(v),
                                     "indovinati_pct": round(100 * sum(x > 0 for x in v) / len(v)) if v else None,
                                     "medio_pct": round(100 * sum(v) / len(v), 2) if v else None}
    return uscita


def in_markdown(oggi: date, tabella: dict[str, Any]) -> str:
    r = [f"## Pagella dei sensori (al {oggi.isoformat()})", "",
         "Ogni segnale con un verso è una previsione: «indovinati» = il titolo è andato nel verso del segnale meglio di "
         "SPY; «medio» = rendimento a favore del segnale, netto di SPY. Sotto 20 casi chiusi è rumore.", "",
         "| Segnale | Casi | 5 sedute: chiusi, indovinati, medio | 20 sedute: chiusi, indovinati, medio |",
         "|---|---:|---|---|"]
    if not tabella:
        r.append("| nessun segnale archiviato | 0 | – | – |")

    def cella(c):
        if not c["chiusi"]:
            return "–"
        return f"{c['chiusi']}, {c['indovinati_pct']}%, {c['medio_pct']:+.2f}%".replace(".", ",")
    for tipo, x in tabella.items():
        r.append(f"| {tipo.replace('_', ' ')} | {x['segnali']} | {cella(x['5g'])} | {cella(x['20g'])} |")
    return "\n".join(r) + "\n"


def prezzi_yahoo(tickers: list[str], inizio: date) -> dict[str, dict[date, float]]:
    import yfinance as yf

    uscita: dict[str, dict[date, float]] = {}
    if not tickers:
        return uscita
    tabella = yf.download(sorted(set(tickers)), start=inizio.isoformat(), auto_adjust=True, progress=False,
                          group_by="ticker", threads=True)
    for t in set(tickers):
        try:
            # Con group_by="ticker" anche un solo recupero può avere colonne a due livelli.
            serie = tabella[t]["Close"] if t in tabella.columns else tabella["Close"]
            uscita[t] = {i.date(): float(v) for i, v in serie.dropna().items()}
        except (KeyError, TypeError):
            continue
    return uscita


def aggiorna(config: Config, oggi: date | None = None, prezzi: dict | None = None) -> Path:
    oggi = oggi or date.today()
    segnali = segnali_archiviati(config.cartella_dati)
    if prezzi is None:
        inizio = min((s["giorno"] for s in segnali), default=oggi) - timedelta(days=5)
        prezzi = prezzi_yahoo([s["ticker"] for s in segnali] + ["SPY"], inizio)
    tabella = valuta(segnali, prezzi)
    cartella = config.cartella_dati / "pagella"
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "sensori.json").write_text(json.dumps({"data": oggi.isoformat(), "tipi": tabella},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    percorso = cartella / "sensori.md"
    percorso.write_text(in_markdown(oggi, tabella), encoding="utf-8")
    return percorso
