"""Gemello ombra: quanto avrebbe reso seguire le proposte del desk, seguite o no da Biro.

Ogni proposta degli agenti (autore diverso da `biro` e dalle fonti `fonte:*` e `stima:*`) vale una taglia fissa in euro,
aperta al `prezzo_riferimento` del giorno di apertura e valutata all'ultima chiusura archiviata dal desk
(o a quella del giorno di chiusura della tesi). Il rendimento è nella valuta del titolo: il cambio è escluso
e lo si dichiara. «Seguita» vuol dire che il book di Biro ha il titolo nella stessa direzione.
"""

from __future__ import annotations

import re
from datetime import date

from .config import Config
from .portafoglio import carica as carica_book
from .punteggi import _storico
from .tesi import Direzione, Registro, Stato, Tesi

_CHIUSURA = re.compile(r"^Stato: \S+ (?:->|→) (chiusa|invalidata)")


def _proposta_del_desk(t: Tesi) -> bool:
    autore = (t.autore or "").strip().lower()
    return bool(autore) and autore != "biro" and not autore.startswith(("fonte:", "stima:"))


def _fine(t: Tesi, oggi: date) -> date:
    if t.stato in (Stato.chiusa, Stato.invalidata):
        chiusure = [v.data for v in t.diario if _CHIUSURA.match(v.nota)]
        if chiusure:
            return min(chiusure[-1], oggi)
    return oggi


def gemello(config: Config, oggi: date | None = None, taglia_eur: float | None = None) -> dict:
    oggi = oggi or date.today()
    if taglia_eur is None:
        taglia_eur = float(config.dati.get("ombra", {}).get("taglia_eur", 1000))
    book = {p.ticker: p.quantita for p in carica_book(config)}
    tesi = [t for t in Registro(config.cartella_tesi).tutte()
            if _proposta_del_desk(t) and t.direzione in (Direzione.long, Direzione.short)]
    esclusi = {"senza_prezzo": [], "senza_quotazione": []}
    candidate = []
    for t in tesi:
        if t.prezzo_riferimento is None:
            esclusi["senza_prezzo"].append(t.id)
        else:
            candidate.append(t)
    prezzi, _ = _storico(config.cartella_dati, oggi, {t.ticker for t in candidate})
    righe = []
    for t in sorted(candidate, key=lambda x: x.id):
        fine = _fine(t, oggi)
        sedute = [g for g in prezzi.get(t.ticker, {}) if t.aperta_il <= g <= fine]
        if not sedute:
            esclusi["senza_quotazione"].append(t.id)
            continue
        seduta = max(sedute)
        finale = prezzi[t.ticker][seduta]
        segno = 1 if t.direzione == Direzione.long else -1
        rendimento = segno * (finale / t.prezzo_riferimento - 1)
        quantita = book.get(t.ticker, 0)
        righe.append({
            "id_tesi": t.id, "ticker": t.ticker, "autore": t.autore, "stato": t.stato.value,
            "direzione": t.direzione.value, "aperta_il": t.aperta_il.isoformat(),
            "prezzo_iniziale": t.prezzo_riferimento, "prezzo_finale": finale,
            "data_prezzo": seduta.isoformat(), "rendimento": rendimento,
            "pnl_eur": taglia_eur * rendimento, "seguita": quantita * segno > 0,
        })
    totali = {}
    for nome, seguita in (("seguite", True), ("non_seguite", False)):
        gruppo = [r for r in righe if r["seguita"] is seguita]
        totali[nome] = {"n": len(gruppo), "pnl_eur": sum(r["pnl_eur"] for r in gruppo),
                        "vincenti": sum(1 for r in gruppo if r["rendimento"] > 0)}
    return {"data": oggi.isoformat(), "taglia_eur": taglia_eur, "righe": righe,
            "totali": totali, "esclusi": esclusi}


def _eur(v: float) -> str:
    return f"{v:+,.0f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def testo(g: dict) -> str:
    righe = [f"# Gemello ombra del {g['data']}", "",
             f"Ogni proposta del desk vale {g['taglia_eur']:.0f} € dal giorno in cui è nata. "
             "Rendimenti in valuta del titolo, cambio escluso.", ""]
    if not g["righe"]:
        righe.append("Nessuna proposta del desk con prezzi sufficienti.")
    else:
        righe.extend(["| Gruppo | Proposte | Vincenti | P&L |", "|---|---:|---:|---:|"])
        for nome, etichetta in (("seguite", "Seguite da Biro"), ("non_seguite", "Non seguite")):
            tot = g["totali"][nome]
            righe.append(f"| {etichetta} | {tot['n']} | {tot['vincenti']} | {_eur(tot['pnl_eur'])} |")
        righe.extend(["", "| Tesi | Autore | Stato | Da | A | Rendimento | P&L | Seguita |",
                      "|---|---|---|---:|---:|---:|---:|---|"])
        for r in g["righe"]:
            righe.append(f"| {r['id_tesi']} | {r['autore']} | {r['stato']} | {r['prezzo_iniziale']} | "
                         f"{r['prezzo_finale']} ({r['data_prezzo']}) | {r['rendimento']:+.1%} | "
                         f"{_eur(r['pnl_eur'])} | {'sì' if r['seguita'] else 'no'} |")
    for chiave, motivo in (("senza_prezzo", "senza prezzo di riferimento"),
                           ("senza_quotazione", "senza chiusure archiviate")):
        if g["esclusi"][chiave]:
            righe.append(f"\nEscluse ({motivo}): {', '.join(g['esclusi'][chiave])}")
    return "\n".join(righe) + "\n"
