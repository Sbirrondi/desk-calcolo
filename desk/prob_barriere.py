"""Probabilità di un'idea con stop e obiettivo entro una scadenza, data la volatilità (22/12/2026).

Moto browniano senza deriva sul logaritmo del prezzo, ucciso alle due barriere (stop e obiettivo): soluzione in serie
di seni (metodo delle immagini), nessun numero casuale. Il controllo è continuo; il desk guarda le chiusure, quindi
le probabilità di tocco sono un po' più alte di quelle vere sulle chiusure giornaliere.

- `p_obiettivo`: tocca l'obiettivo prima dello stop entro la scadenza.
- `p_successo`: `p_obiettivo` più la probabilità di arrivare alla scadenza senza toccare nulla e in guadagno; è il
  «successo» della pagella delle idee macro (R positivo).
- `p_senza_tempo`: lo stesso tocco senza scadenza, cioè distanza dello stop / (stop + obiettivo), la regola usata prima.
"""

from __future__ import annotations

import math


def probabilita(entrata: float, stop: float, obiettivo: float, vol_annua_pct: float, sedute: int,
                termini: int = 400, soglia: float = 0.0) -> dict | None:
    """Probabilità per un'idea long (obiettivo sopra) o short (obiettivo sotto) con vol annua in % e sedute alla scadenza.

    `soglia`: rendimento (log, nel verso dell'idea) che serve alla scadenza per chiudere in guadagno; 0 senza costi,
    positivo se commissioni e carry pesano contro. Gli stop e l'obiettivo restano sul prezzo di mercato."""
    if not (entrata and stop and obiettivo and vol_annua_pct and vol_annua_pct > 0) or min(entrata, stop, obiettivo) <= 0:
        return None
    b = abs(math.log(entrata / stop))       # distanza dallo stop
    a = abs(math.log(obiettivo / entrata))  # distanza dall'obiettivo
    if a == 0 or b == 0 or (obiettivo - entrata) * (entrata - stop) <= 0:
        return None
    L = a + b
    senza_tempo = b / L
    if sedute <= 0:
        return {"p_obiettivo": 0.0, "p_successo": 0.0, "p_senza_tempo": round(senza_tempo, 3)}
    var_t = (vol_annua_pct / 100) ** 2 * sedute / 252
    th = min(max(soglia, -b), a)
    ob, vivo_su = senza_tempo, 0.0
    for n in range(1, termini + 1):
        k = n * math.pi / L
        e = math.exp(-k * k * var_t / 2)
        if e < 1e-12:
            break
        s0 = math.sin(k * b)
        ob -= 2 * (-1) ** (n + 1) / (n * math.pi) * s0 * e
        vivo_su += 2 / (n * math.pi) * s0 * (math.cos(k * (b + th)) - (-1) ** n) * e
    ob = min(max(ob, 0.0), 1.0)
    return {"p_obiettivo": round(ob, 3), "p_successo": round(min(ob + max(vivo_su, 0.0), 1.0), 3),
            "p_senza_tempo": round(senza_tempo, 3)}


def vol_storica(chiusure: dict[str, float], fino_a: str | None = None, sedute: int = 250) -> float | None:
    """Volatilità annua in % dai rendimenti logaritmici delle ultime `sedute` chiusure (fino a `fino_a` compreso)."""
    v = [float(chiusure[g]) for g in sorted(chiusure) if chiusure[g] and (fino_a is None or g <= fino_a)]
    r = [math.log(y / x) for x, y in zip(v, v[1:]) if x > 0 and y > 0][-sedute:]
    if len(r) < 20:
        return None
    m = sum(r) / len(r)
    return 100 * math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1) * 252)


def sedute_tra(dal: str, al: str) -> int:
    """Sedute approssimate tra due date ISO (giorni di calendario × 252/365)."""
    from datetime import date

    return max(0, round((date.fromisoformat(al) - date.fromisoformat(dal)).days * 252 / 365))
