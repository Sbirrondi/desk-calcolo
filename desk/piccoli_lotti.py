"""H1: offerte di riacquisto con priorità ai piccoli lotti (SEC SC TO-I), misurate per un conto da circa 1.000 €.

Regole scritte prima in `analisi/claude/2026-12-23-piccoli-lotti-regole.md` (repo privato). Gli eventi (2023-2026) vengono dai
documenti finali delle offerte su EDGAR (risultati finali), letti a mano il 23/12/2026; i prezzi da Yahoo, riportati al
valore nominale di quel giorno (si tolgono i frazionamenti successivi). Gira nelle Actions pubbliche (controllo.yml, modo
`piccoli_lotti`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

FILE = Path("dati/backtest/piccoli_lotti.json")
CAPITALE_USD = 1100.0       # circa 1.000 €
ORDINE = 1.0                # IBKR, commissione fissa minima
CAMBIO = 0.001              # andata e ritorno
ALIQUOTA = 0.26
RITENUTA = 0.15             # trattato Italia-USA con W-8BEN, sui proventi lordi


@dataclass(frozen=True)
class Evento:
    ticker: str
    scadenza: str            # ultimo giorno dell'offerta
    pagamento: float         # contanti per azione, oppure azioni nuove per azione nello scambio
    proporzione: float | None  # quota accettata ai non piccoli lotti (None = nessun riparto)
    nuovo: str | None = None   # titolo ricevuto nello scambio
    fonte: str = ""
    ritirata: bool = False     # offerta ritirata: `scadenza` = giorno dell'annuncio del ritiro


EVENTI = [
    # 2023: aggiunti dopo la prima corsa (17 eventi fatti, sotto i 20 richiesti); InterDigital esclusa (risultati
    # finali solo in un comunicato non depositato come testo), Imperial Oil esclusa (offerta canadese).
    # Dagli annunci iniziali (SC TO-I) 2023-2026, per togliere l'errore di partire dai risultati finali: Cummins/Atmus,
    # Zhihu, Elevai (ritirata), Arbutus, Beacon Topco, Utah Medical. ATI Physical Therapy e National Healthcare
    # Properties non lette (documenti non raggiungibili o senza termini).
    Evento("CMI", "2024-03-13", 12.0298, 0.0699, nuovo="ATMU", fonte="0001104659-24-035612"),
    Evento("ZH", "2024-10-30", 3.50, None, fonte="0001104659-24-112441"),
    Evento("ELAB", "2024-11-22", 0.0, None, fonte="0001213900-24-101681", ritirata=True),
    Evento("ABUS", "2026-09-29", 5.00, 0.556, fonte="0001104659-26-112579"),
    Evento("CLYD", "2026-10-19", 6.6609, None, fonte="0001104659-26-117528"),
    Evento("UTMD", "2026-10-27", 75.00, None, fonte="0001096906-26-001646"),
    Evento("AVTA", "2023-02-24", 30.00, 0.939, fonte="0001839882-23-005458"),
    Evento("CORT", "2023-03-31", 22.00, None, fonte="0001193125-23-092208"),
    Evento("VVV", "2023-06-08", 38.00, None, fonte="0001193125-23-165709"),
    Evento("PMCB", "2023-06-09", 3.25, 0.83, fonte="0001683168-23-004178"),  # quota stimata dai numeri del documento
    Evento("OPY", "2023-06-28", 40.00, None, fonte="0001104659-23-078797"),
    Evento("DBI", "2023-07-07", 10.00, None, fonte="0001193125-23-185694"),
    Evento("JNJ", "2023-08-18", 8.0324, 0.2323, nuovo="KVUE", fonte="0001628280-23-030300"),
    Evento("TNET", "2023-08-28", 107.00, 0.52, fonte="0001104659-23-097082"),  # quota stimata dai numeri del documento
    Evento("OSPN", "2023-12-11", 10.50, 0.74, fonte="0001999371-23-000996"),
    Evento("CNNE", "2024-04-01", 22.95, None, fonte="0001193125-24-087503"),
    Evento("GPRK", "2024-04-17", 10.00, None, fonte="0000950103-24-005538"),
    Evento("MNST", "2024-06-05", 53.00, 0.4718, fonte="0001104659-24-069878"),
    Evento("INCY", "2024-06-10", 60.00, 0.935, fonte="0001104659-24-071072"),
    Evento("COKE", "2024-06-18", 925.00, None, fonte="0001193125-24-165192"),
    Evento("RUM", "2025-02-04", 7.50, 0.9991, fonte="0001213900-25-010284"),
    Evento("WEX", "2025-03-25", 154.00, 0.9955, fonte="0001140361-25-011326"),
    Evento("SQFT", "2025-05-05", 0.68, None, fonte="0001641172-25-009066"),
    Evento("CFNB", "2025-06-24", 18.50, 0.493, fonte="0000803016-25-000020"),
    Evento("TORO", "2025-08-07", 2.75, None, fonte="0001140361-25-030219"),
    Evento("MTBLY", "2025-09-30", 2.95, None, fonte="0001104659-25-096407"),
    Evento("LEN", "2025-11-21", 4.1367, 0.0860, nuovo="MRP", fonte="0001193125-25-300679"),
    Evento("ANEB", "2026-01-26", 3.50, 0.0347, fonte="0001493152-26-004156"),
    Evento("MLCI", "2026-02-02", 9.43, 0.5, fonte="0002051820-26-000024"),  # ripartita, quota non pubblicata
    Evento("YEXT", "2026-03-18", 5.75, 0.385, fonte="0001104659-26-032449"),
    Evento("WIX", "2026-04-01", 92.00, None, fonte="0001178913-26-001986"),
    Evento("SCHL", "2026-04-20", 40.00, None, fonte="0001193125-26-173633"),
    Evento("RBNE", "2026-04-23", 3.00, 0.4207, fonte="0001140361-26-017143"),
    Evento("EXFY", "2026-06-10", 1.20, None, fonte="0001476840-26-000063"),
    Evento("HTT", "2026-06-24", 3.20, 0.888, fonte="0001104659-26-078464"),
    Evento("OPTU", "2026-06-30", 2.50, 0.486, fonte="0001213900-26-075249"),
    Evento("MDT", "2026-10-09", 4.5939, 0.1829, nuovo="MMED", fonte="0001628280-26-065823"),
    Evento("MYPS", "2026-12-10", 5.50, None, fonte="0001823878-26-000085"),
]


def nominale(chiusure: pd.Series, frazionamenti: pd.Series) -> pd.Series:
    """Yahoo rettifica le chiusure per i frazionamenti successivi: si rimette il prezzo di quel giorno."""
    fattore = pd.Series(1.0, index=chiusure.index)
    for d, r in frazionamenti.items():
        if r and r > 0:
            fattore[chiusure.index < pd.Timestamp(d).tz_localize(None)] *= r
    return chiusure * fattore


def esito(e: Evento, prezzi: pd.Series, nuovo: pd.Series | None, anticipo: int,
          capitale: float = CAPITALE_USD) -> dict:
    """Compra alla chiusura di `anticipo` sedute prima della scadenza, consegna tutto (piccolo lotto, mai ripartito)."""
    s = prezzi.dropna()
    scad = pd.Timestamp(e.scadenza)
    prima = s[s.index <= scad]
    if len(prima) <= anticipo:
        return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "prezzi mancanti"}
    p = float(prima.iloc[-1 - anticipo])
    azioni = min(99, math.floor(capitale / p))
    if azioni < 1:
        return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "un'azione costa più del capitale",
                "prezzo": round(p, 4)}
    if e.ritirata:
        dopo = s[s.index > scad]
        if dopo.empty:
            return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "prezzi mancanti dopo il ritiro"}
        costo = azioni * p
        incasso = azioni * float(dopo.iloc[0])          # venduta alla chiusura della seduta dopo l'annuncio
        lordo = incasso - costo - 2 * ORDINE - CAMBIO * costo
        netto = lordo - ALIQUOTA * max(lordo, 0.0)
        return {"ticker": e.ticker, "anticipo": anticipo, "fatto": True, "ritirata": True, "prezzo": round(p, 4),
                "offerta": None, "azioni": azioni, "impegno": round(costo, 2), "sconto": None,
                "ripartita": False, "netto": round(netto, 2), "netto_ritenuta_persa": round(netto, 2),
                "ritenuta_15": 0.0}
    if e.nuovo:
        if nuovo is None or nuovo.dropna().empty:
            return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "prezzi del titolo nuovo mancanti"}
        dopo = nuovo.dropna()
        dopo = dopo[dopo.index > scad]
        if len(dopo) < 3:
            return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "titolo nuovo senza prezzi dopo"}
        valore_unit = e.pagamento * float(dopo.iloc[2])   # azioni consegnate dopo ~3 sedute, vendute alla chiusura
        ordini = 2
    else:
        valore_unit = e.pagamento
        ordini = 1
    if valore_unit <= p:
        return {"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "prezzo di mercato sopra l'offerta",
                "prezzo": round(p, 4), "offerta": round(valore_unit, 4)}
    costo = azioni * p
    incasso = azioni * valore_unit
    lordo = incasso - costo - ordini * ORDINE - CAMBIO * costo
    netto = lordo - ALIQUOTA * max(lordo, 0.0)
    ritenuta_persa = 0.0 if e.nuovo else RITENUTA * incasso   # lo scambio (art. 355) non ha ritenuta
    return {"ticker": e.ticker, "anticipo": anticipo, "fatto": True, "prezzo": round(p, 4),
            "offerta": round(valore_unit, 4), "azioni": azioni, "impegno": round(costo, 2),
            "sconto": round(valore_unit / p - 1, 4), "ripartita": e.proporzione is not None,
            "netto": round(netto, 2), "netto_ritenuta_persa": round(netto - ritenuta_persa, 2),
            "ritenuta_15": round(RITENUTA * incasso if not e.nuovo else 0.0, 2)}


def sintesi(righe: list[dict]) -> dict:
    fatti = [r for r in righe if r.get("fatto")]
    if not fatti:
        return {"eventi_fatti": 0}
    nett = [r["netto"] for r in fatti]
    persa = [r["netto_ritenuta_persa"] for r in fatti]
    return {"eventi": len(righe), "eventi_fatti": len(fatti),
            "netto_medio": round(sum(nett) / len(nett), 2), "netto_totale": round(sum(nett), 2),
            "quota_in_guadagno": round(sum(x > 0 for x in nett) / len(nett), 3),
            "peggiore": round(min(nett), 2),
            "netto_medio_ritenuta_persa": round(sum(persa) / len(persa), 2),
            "solo_ripartite_netto_medio": round(
                (lambda xs: sum(xs) / len(xs) if xs else 0.0)([r["netto"] for r in fatti if r["ripartita"]]), 2)}


def verdetto(s: dict) -> str:
    if s.get("eventi_fatti", 0) < 20:
        return "eventi insufficienti"
    ok = s["netto_medio"] >= 10 and s["quota_in_guadagno"] >= 0.75 and s["peggiore"] >= -110
    return "passa (da verificare la replicabilità con IBKR)" if ok else "bocciata"


def _storia(t: str) -> pd.Series | None:  # pragma: no cover - rete
    import yfinance as yf
    try:
        tk = yf.Ticker(t)
        h = tk.history(start="2022-11-01", auto_adjust=False, actions=True)
    except Exception:
        return None
    if h.empty:
        return None
    h.index = h.index.tz_localize(None)
    return nominale(h["Close"], h["Stock Splits"][h["Stock Splits"] > 0])


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    cache = {}
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "eventi": [], "sintesi": {}}
    for anticipo in (5, 10):
        righe = []
        for e in EVENTI:
            for t in filter(None, [e.ticker, e.nuovo]):
                if t not in cache:
                    cache[t] = _storia(t)
            if cache[e.ticker] is None:
                righe.append({"ticker": e.ticker, "anticipo": anticipo, "fatto": False, "motivo": "nessun prezzo"})
                continue
            righe.append(esito(e, cache[e.ticker], cache.get(e.nuovo) if e.nuovo else None, anticipo))
        s = sintesi(righe)
        s["verdetto"] = verdetto(s)
        out["eventi"] += righe
        out["sintesi"][f"anticipo_{anticipo}"] = s
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out["sintesi"], indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
