"""Funzioni sul rapporto CFTC Traders in Financial Futures, condivise da `desk fx` e `desk cftc-mercati`.

Nessuna dipendenza dal resto del desk: il modulo va anche nel repo pubblico `desk-calcolo` (lista bianca).
"""

from __future__ import annotations

import json
from datetime import date


def leggi_raccolta(config, oggi: date) -> dict:
    """Nel giro pubblico la raccolta privata non esiste. FX resta autonomo."""
    try:
        dati = json.loads((config.cartella_dati / "cftc/raccolta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dati if isinstance(dati, dict) and dati.get("data") == oggi.isoformat() else {}


def leggi_cftc(righe: list[dict]) -> list[dict]:
    """Righe Socrata del rapporto TFF -> settimane in ordine di data con netto dei fondi a leva e dei gestori."""
    uscita = {}
    for r in righe or []:
        try:
            giorno = date.fromisoformat(str(r["report_date_as_yyyy_mm_dd"])[:10])
            oi = float(r["open_interest_all"])
            lev = float(r["lev_money_positions_long"]) - float(r["lev_money_positions_short"])
            am_ = float(r.get("asset_mgr_positions_long") or 0) - float(r.get("asset_mgr_positions_short") or 0)
        except (KeyError, ValueError, TypeError):
            continue
        if oi > 0:
            uscita[giorno] = {"giorno": giorno.isoformat(), "oi": oi, "leva_netto": lev, "gestori_netto": am_,
                              "leva_pct_oi": round(100 * lev / oi, 1)}
    return [uscita[g] for g in sorted(uscita)]


def percentile(valori: list[float], x: float) -> int:
    return round(100 * sum(v <= x for v in valori) / len(valori)) if valori else 50


def posizionamento(settimane: list[dict], p: dict) -> dict | None:
    """Ultima settimana, variazione sulla precedente e percentile della posizione dei fondi a leva (% dell'OI)."""
    if len(settimane) < 2:
        return None
    storia = settimane[-p["settimane_cftc"]:]
    u, prima = storia[-1], storia[-2]
    pct = percentile([s["leva_pct_oi"] for s in storia], u["leva_pct_oi"])
    soglia = p["percentile_affollato"]
    return {"giorno": u["giorno"], "leva_pct_oi": u["leva_pct_oi"], "leva_netto": round(u["leva_netto"]),
            "gestori_netto": round(u["gestori_netto"]), "var_settimana_pp": round(u["leva_pct_oi"] - prima["leva_pct_oi"], 1),
            "percentile": pct, "settimane": len(storia),
            "storia": [[s["giorno"], s["leva_pct_oi"]] for s in storia[-104:]],
            "affollato": "lungo" if pct >= soglia else "corto" if pct <= 100 - soglia else None}
