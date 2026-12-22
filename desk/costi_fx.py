"""Carry dei benchmark contro carry del broker sui cambi seguiti da `desk fx` (22/12/2026).

Per ogni valuta contro euro e per i due versi (euro lungo, euro corto):
- **carry dei benchmark**: tasso dell'euro meno quello della valuta (o il contrario), dai dati del desk (€STR, SOFR,
  tassi ufficiali BRI). È quello che incassa un future, perché il prezzo a termine incorpora il differenziale;
- **carry col broker, a pronti**: chi compra euro prende in prestito la valuta al benchmark + `spread_prestito_pp` e
  tiene euro che rendono il benchmark − `spread_deposito_pp`, mai sotto zero (tariffe pubbliche IBKR, pagina «Margin
  Rates and Financing» letta il 22/12/2026). È il caso migliore: sotto le soglie senza interessi la liquidità non
  rende nulla e il conto preciso lo fa `conto_ue.carry_spot_pp` nel privato;
- **costo a 1, 3 e 6 mesi** (21, 63, 126 sedute) in % del nozionale: carry contro più commissioni andata e ritorno
  (a pronti 0,2 pb del controvalore con minimo 2 $ a ordine; micro future CME 0,15 $ di commissione più 0,24 $ di
  borsa a contratto e lato, e un rinnovo a trimestre: pagine IBKR «Commissions Spot Currencies» e «Commissions
  Futures» lette il 22/12/2026, tariffa di borsa CME del 26/10/2026);
- **effetto sulla probabilità**: di quanti punti il costo da solo abbassa la probabilità di chiudere in guadagno
  di un'idea tipo del desk (stop a 1,5 deviazioni mensili, obiettivo 2 volte lo stop), con `prova_caso_macro`.

Una direzione è **persa in partenza** su uno strumento quando il costo da solo toglie almeno `soglia_persa` punti
(0,03, la stessa soglia della regola g): servirebbe un vantaggio doppio per passare la prova.

I micro future CME sono tutti contro dollaro: per euro/dollaro basta M6E, per gli incroci servono due gambe (M6E e
il future della valuta), con il doppio delle commissioni e taglie che non combaciano. Funzioni pure, nessuna rete.
"""
from __future__ import annotations

import math

from .prova_caso_macro import prova

PREDEFINITI = {
    "spread_prestito_pp": 1.5,
    "spread_deposito_pp": 0.5,
    "commissioni_spot_pct": 0.02,     # andata e ritorno: 2 × minimo 2 $ su un ordine da ~20.000 €
    "commissioni_future_pct": 0.006,  # andata e ritorno: 2 × 0,39 $ su ~13.000 $ (M6E); per gamba
    "orizzonti_sedute": [21, 63, 126],
    "soglia_persa": 0.03,
    "stop_deviazioni_mensili": 1.5,
    "obiettivo_volte_stop": 2.0,
}
# Micro future CME contro dollaro (CME Group, E-micro FX): None dove non c'è.
MICRO = {"USD": "M6E", "GBP": "M6B", "JPY": "MJY", "CHF": "MSF", "AUD": "M6A", "CAD": "MCD"}


def carry_broker_pp(verso_euro: int, tasso_eur: float, tasso_valuta: float, p: dict) -> float:
    """Carry annuo a pronti col broker, saldi sopra le soglie (caso migliore)."""
    sp, sd = p["spread_prestito_pp"], p["spread_deposito_pp"]
    if verso_euro > 0:
        return round(max(tasso_eur - sd, 0) - (tasso_valuta + sp), 2)
    return round(max(tasso_valuta - sd, 0) - (tasso_eur + sp), 2)


def _effetto(c: dict, verso: int, sedute: int, carry: float, commissioni: float, p: dict) -> float | None:
    x, vol = c.get("valore"), c.get("vol_3m")
    if not x or not vol:
        return None
    stop = p["stop_deviazioni_mensili"] * vol / math.sqrt(12)
    ob = p["obiettivo_volte_stop"] * stop
    idea = {"ingresso": x, "stop": x * (1 - verso * stop / 100), "obiettivo": x * (1 + verso * ob / 100),
            "lato": "long" if verso > 0 else "short", "vol_pct": vol, "sedute": sedute}
    t = prova(idea, "fx", "spot", carry, {"costi_pct": {"spot": commissioni, "future": commissioni}})
    return None if t is None else round(t["p_netta"] - t["p_caso"], 3)


def tabella(coppie: dict, p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    righe = []
    for v, c in coppie.items():
        te, tv = (c.get("tasso_eur") or {}).get("valore"), (c.get("tasso_valuta") or {}).get("valore")
        if te is None or tv is None:
            continue
        gambe = 1 if v == "USD" else 2
        for verso in (1, -1):
            bench = round(verso * (te - tv), 2)
            broker = carry_broker_pp(verso, te, tv, p)
            riga = {"valuta": v, "coppia": c.get("coppia") or f"EUR{v}", "verso": verso,
                    "lato": "euro lungo" if verso > 0 else "euro corto", "carry_benchmark_pp": bench,
                    "carry_broker_pp": broker, "future": MICRO.get(v) and ("M6E" if v == "USD" else f"M6E + {MICRO[v]}"),
                    "orizzonti": []}
            for s in p["orizzonti_sedute"]:
                rinnovi = s // 63
                c_spot = round(-broker * s / 252 + p["commissioni_spot_pct"], 3)
                c_fut = round(-bench * s / 252 + p["commissioni_future_pct"] * gambe * (1 + rinnovi), 3)
                e_spot = _effetto(c, verso, s, broker, p["commissioni_spot_pct"], p)
                e_fut = _effetto(c, verso, s, bench, p["commissioni_future_pct"] * gambe * (1 + rinnovi), p)
                riga["orizzonti"].append({
                    "sedute": s, "costo_spot_pct": c_spot, "costo_future_pct": c_fut,
                    "effetto_spot": e_spot, "effetto_future": e_fut,
                    "persa_spot": e_spot is not None and e_spot <= -p["soglia_persa"] + 1e-9,
                    "persa_future": e_fut is not None and e_fut <= -p["soglia_persa"] + 1e-9,
                    "future_conviene": c_fut < c_spot})
            righe.append(riga)
    return righe


def controllo_idea(c: dict, valuta: str, verso: int, sedute: int, p: dict | None = None) -> dict | None:
    """Lo stesso controllo della tabella all'orizzonte esatto di un'idea."""
    p = {**PREDEFINITI, **(p or {})}
    te, tv = (c.get("tasso_eur") or {}).get("valore"), (c.get("tasso_valuta") or {}).get("valore")
    if te is None or tv is None:
        return None
    gambe = 1 if valuta == "USD" else 2
    bench, broker = round(verso * (te - tv), 2), carry_broker_pp(verso, te, tv, p)
    e_spot = _effetto(c, verso, sedute, broker, p["commissioni_spot_pct"], p)
    e_fut = _effetto(c, verso, sedute, bench, p["commissioni_future_pct"] * gambe * (1 + sedute // 63), p)
    if e_spot is None:
        return None
    return {"effetto_spot": e_spot, "effetto_future": e_fut, "carry_broker_pp": broker, "carry_benchmark_pp": bench,
            "persa_spot": e_spot <= -p["soglia_persa"] + 1e-9,
            "persa_future": e_fut is not None and e_fut <= -p["soglia_persa"] + 1e-9,
            "future": MICRO.get(valuta) and ("M6E" if valuta == "USD" else f"M6E + {MICRO[valuta]}")}


def _n(x, cif: int = 2) -> str:
    return "n.d." if x is None else f"{x:+.{cif}f}".replace(".", ",")


def in_markdown(righe: list[dict]) -> list[str]:
    if not righe:
        return []
    r = ["", "## Carry dei benchmark contro carry del broker", "",
         "Costo in % del nozionale (carry contro più commissioni) a 1, 3 e 6 mesi, a pronti col broker e col micro "
         "future; tra parentesi di quanti punti il costo da solo abbassa la probabilità di chiudere in guadagno di "
         "un'idea tipo. **persa** = almeno 3 punti: direzione persa in partenza su quello strumento.", "",
         "| Coppia | Verso | Carry benchmark | Carry broker | A pronti 1m / 3m / 6m | Future | Future 1m / 3m / 6m |",
         "|---|---|---:|---:|---|---|---|"]
    for x in righe:
        def celle(chiave_c, chiave_e, chiave_p):
            return " / ".join(f"{_n(-o[chiave_c])}% ({_n(100 * o[chiave_e], 0) if o[chiave_e] is not None else 'n.d.'})"
                              + (" **persa**" if o[chiave_p] else "") for o in x["orizzonti"])
        r.append(f"| {x['coppia']} | {x['lato']} | {_n(x['carry_benchmark_pp'])} pp | {_n(x['carry_broker_pp'])} pp | "
                 f"{celle('costo_spot_pct', 'effetto_spot', 'persa_spot')} | {x['future'] or '—'} | "
                 f"{celle('costo_future_pct', 'effetto_future', 'persa_future')} |")
    r += ["", "Carry col broker nel caso migliore (saldi sopra le soglie senza interessi); il conto preciso per le idee "
              "nuove è nel blocco «Da un conto UE». Fonti: tariffe IBKR lette il 22/12/2026; tassi dei benchmark del desk."]
    return r
