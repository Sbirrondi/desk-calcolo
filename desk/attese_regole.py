"""Regole scritte da seguire solo in simulato alla prossima occasione: controllo ogni mattina (23/12/2026).

Oggi c'è la **lista nelle crisi** (`analisi/claude/2026-12-23-lista-crisi-regole.md`): scatta quando SPY chiude almeno
il 20% sotto il massimo delle ultime 252 sedute; un nuovo episodio solo dopo un nuovo massimo. Il giorno dopo si
comprano in simulato 5 titoli a caso tra i membri dell'S&P 500 scesi almeno del 50% e la stessa somma in SPY.
Legge le chiusure pubbliche (`dati/mercato/chiusure.json`); quando scatta scrive una riga per il brief. Senza rete."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

FINESTRA = 252
CALO = 0.20


def stato_crisi(chiusure: dict[str, float]) -> dict:
    giorni = sorted(chiusure)
    c = [float(chiusure[g]) for g in giorni]
    if len(c) < FINESTRA:
        return {"errore": f"storia corta: {len(c)} sedute"}
    armato, ultimo_segnale = True, None
    for i in range(FINESTRA - 1, len(c)):
        mx = max(c[i - FINESTRA + 1:i + 1])
        if not armato and c[i] >= mx:
            armato = True
        if armato and c[i] <= mx * (1 - CALO):
            armato, ultimo_segnale = False, giorni[i]
    mx = max(c[-FINESTRA:])
    calo = 1 - c[-1] / mx
    return {"seduta": giorni[-1], "spy": round(c[-1], 2), "massimo_252": round(mx, 2), "calo": round(calo, 4),
            "soglia": CALO, "armato": armato, "ultimo_segnale": ultimo_segnale,
            "scatta_oggi": ultimo_segnale == giorni[-1]}


def raccogli(config, oggi: date | None = None) -> dict:
    oggi = oggi or date.today()
    dati = json.loads((config.cartella_dati / "mercato" / "chiusure.json").read_text(encoding="utf-8"))
    spy = ((dati.get("simboli") or {}).get("SPY") or {}).get("chiusure") or {}
    crisi = stato_crisi(spy)
    righe = []
    if crisi.get("scatta_oggi"):
        righe.append(f"Lista nelle crisi: SPY {crisi['calo'] * 100:.1f}% sotto il massimo a un anno. Domani in simulato "
                     "5 titoli dell'S&P 500 scesi del 50%, 1.000 € ciascuno, e la stessa somma in SPY; uscita dopo 252 "
                     "sedute (regola del 23/12, non si cambia).")
    esito = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "lista_crisi": crisi, "righe_brief": righe}
    d = config.cartella_dati / "attese"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "ultimo.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return esito
