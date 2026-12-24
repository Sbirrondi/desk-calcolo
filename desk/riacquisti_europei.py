"""Riacquisti pubblici europei con precedenza fino a 100 azioni: il premio incassato da un ordine di 1.000 €.

Regole scritte prima in `analisi/claude/2026-12-24-riacquisti-europei-regole.md` (repo privato). Eventi letti a mano nei
documenti d'offerta (`config/riacquisti_europei.yaml`), prezzi da Yahoo. Gira nelle Actions pubbliche (controllo.yml, modo
`piccoli_lotti`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import yaml

CONFIG = Path("config/riacquisti_europei.yaml")
FILE = Path("dati/backtest/riacquisti_europei.json")
CAPITALE = 1000.0
ORDINE = 3.0               # minimo di Interactive Brokers su Xetra
SCARTO = 0.005             # metà denaro-lettera e slittamento su titoli piccoli
ALIQUOTA = 0.26
RITENUTA_DE = 0.26375      # solo per il caso peggiore: trattenuta sul ricavato e mai recuperata
METRO_ANNUO = 0.054        # S&P 500 tenuto, netto (metro del desk)
VARIANTI = ("5_sedute_prima", "prima_seduta")


def carica(percorso: Path = CONFIG) -> list[dict]:
    dati = yaml.safe_load(Path(percorso).read_text(encoding="utf-8"))
    return dati["eventi"]


def esito(e: dict, prezzi: pd.Series, variante: str, capitale: float = CAPITALE) -> dict:
    """Compra alla chiusura, consegna tutto entro il limite dei piccoli, incassa il prezzo finale dell'offerta."""
    base = {"nome": e["nome"], "ticker": e["ticker"], "variante": variante}
    s = prezzi.dropna()
    inizio, scad = pd.Timestamp(e["inizio"]), pd.Timestamp(e["scadenza"])
    dentro = s[(s.index >= inizio) & (s.index <= scad)]
    if len(dentro) < 6:
        return {**base, "fatto": False, "motivo": "prezzi mancanti"}
    # la proroga si conosce solo dopo: le 5 sedute si contano dalla scadenza scritta all'inizio
    noti = dentro[dentro.index <= pd.Timestamp(e.get("scadenza_iniziale") or e["scadenza"])]
    if variante == VARIANTI[0] and len(noti) < 6:
        return {**base, "fatto": False, "motivo": "periodo iniziale più corto di 5 sedute"}
    giorno = noti.index[-6] if variante == VARIANTI[0] else dentro.index[0]
    p = float(dentro[giorno])
    # il prezzo noto quel giorno: se la società lo alza dopo, chi ha già consegnato riceve comunque quello finale
    noto = e["prezzo"]
    if e.get("prezzo_iniziale") and giorno < pd.Timestamp(e["data_cambio_prezzo"]):
        noto = e["prezzo_iniziale"]
    if p >= noto:
        return {**base, "fatto": False, "motivo": "prezzo di mercato sopra l'offerta", "prezzo": round(p, 3), "offerta": noto}
    azioni = min(e.get("limite", 100), math.floor((capitale - ORDINE) / (p * (1 + SCARTO))))
    if azioni < 1:
        return {**base, "fatto": False, "motivo": "un'azione costa più del capitale", "prezzo": round(p, 3)}
    costo = azioni * p * (1 + SCARTO) + ORDINE
    if e.get("ritirata"):
        dopo = s[s.index > scad]
        if dopo.empty:
            return {**base, "fatto": False, "motivo": "prezzi mancanti dopo il ritiro"}
        incasso = azioni * float(dopo.iloc[0]) * (1 - SCARTO) - ORDINE
    else:
        incasso = azioni * e["prezzo"]
    lordo = incasso - costo
    netto = lordo - ALIQUOTA * max(lordo, 0.0)
    fine = pd.Timestamp(e.get("pagamento") or scad + pd.Timedelta(days=12))
    giorni = (fine - giorno).days
    # senza la precedenza: quota dei grandi; il resto resta bloccato fino al pagamento e si vende a quella chiusura
    dopo = s[s.index >= fine]
    quota = e.get("quota_grandi")
    senza = None
    if quota is not None and not dopo.empty and not e.get("ritirata"):
        prese = math.floor(azioni * quota)
        resto = azioni - prese
        lordo_s = prese * e["prezzo"] + (resto * float(dopo.iloc[0]) * (1 - SCARTO) - ORDINE if resto else 0) - costo
        senza = round(lordo_s - ALIQUOTA * max(lordo_s, 0.0), 2)
    return {**base, "fatto": True, "giorno": str(giorno.date()), "prezzo": round(p, 3), "offerta": e["prezzo"],
            "azioni": azioni, "impegno": round(costo, 2), "sconto": round(e["prezzo"] / p - 1, 4), "netto": round(netto, 2),
            "netto_ritenuta_persa": round(netto - RITENUTA_DE * incasso, 2), "giorni": giorni,
            "sp500": round(costo * METRO_ANNUO * giorni / 365, 2), "senza_precedenza": senza,
            "quota_grandi": quota, "dopo_pagamento": round(float(dopo.iloc[0]) / p - 1, 4) if not dopo.empty else None}


def sintesi(righe: list[dict]) -> dict:
    fatti = [r for r in righe if r.get("fatto")]
    if not fatti:
        return {"eventi": len(righe), "eventi_fatti": 0}
    n = sorted(r["netto"] for r in fatti)
    meta = len(n) // 2
    mediana = n[meta] if len(n) % 2 else (n[meta - 1] + n[meta]) / 2
    migliori3 = n[:-3]
    return {"eventi": len(righe), "eventi_fatti": len(fatti), "netto_medio": round(sum(n) / len(n), 2),
            "netto_mediano": round(mediana, 2), "peggiore": n[0], "migliore": n[-1],
            "quota_in_guadagno": round(sum(x > 0 for x in n) / len(n), 3),
            "senza_i_3_migliori": round(sum(migliori3) / len(migliori3), 2) if migliori3 else None,
            "sp500_medio": round(sum(r["sp500"] for r in fatti) / len(fatti), 2),
            "ritenuta_persa_medio": round(sum(r["netto_ritenuta_persa"] for r in fatti) / len(fatti), 2)}


def verdetto(s: dict) -> str:
    """Soglie scritte prima: 15 eventi, media >= 10 € anche senza i 3 migliori, mediana > 0, 75% in guadagno, perdita <= 100 €."""
    if s.get("eventi_fatti", 0) == 0:
        return "nessun evento"
    ok = (s["netto_medio"] >= 10 and s["netto_mediano"] > 0 and s["quota_in_guadagno"] >= 0.75 and s["peggiore"] >= -100
          and s["senza_i_3_migliori"] is not None and s["senza_i_3_migliori"] >= 10)
    if s["eventi_fatti"] < 15:
        return "eventi insufficienti: " + ("promettente, da provare dal vivo una volta" if s["netto_medio"] >= 10 else "non promettente")
    return "passa" if ok else "bocciata"


def _storia(t: str, dal: str) -> pd.Series | None:  # pragma: no cover - rete
    import yfinance as yf

    from .piccoli_lotti import nominale
    try:
        h = yf.Ticker(t).history(start=dal, auto_adjust=False, actions=True)
    except Exception:
        return None
    if h.empty:
        return None
    h.index = h.index.tz_localize(None)
    return nominale(h["Close"], h["Stock Splits"][h["Stock Splits"] > 0])


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    eventi = [e for e in carica() if e.get("precedenza") and e.get("ticker") and e.get("inizio") and e.get("scadenza")]
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "eventi": [], "sintesi": {}}
    cache = {}
    for e in eventi:
        for t in [e["ticker"], *e.get("alternativi", [])]:
            if cache.get(e["ticker"]) is None:
                cache[e["ticker"]] = _storia(t, "2010-01-01")
    for v in VARIANTI:
        righe = [esito(e, cache[e["ticker"]], v) if cache[e["ticker"]] is not None else
                 {"nome": e["nome"], "ticker": e["ticker"], "variante": v, "fatto": False, "motivo": "nessun prezzo"}
                 for e in eventi]
        s = sintesi(righe)
        out["sintesi"][v] = {**s, "verdetto": verdetto(s)}
        out["eventi"] += righe
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
