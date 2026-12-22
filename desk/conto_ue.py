"""Dimensione e costo delle idee a regole su un conto IBKR UE (22/12/2026, solo per le idee nuove).

Per ogni idea di `desk fx` e `desk materie`:
- **strumento**: il primo di `config/strumenti_ue_macro.yaml` che sta nei limiti (future a contratti interi, FX spot o
  ETC con nozionale libero; gli ETC solo long);
- **dimensione**: la più grande che rispetta insieme la perdita massima allo stop (500 €) e il tetto alla leva
  (`leva_max` × `capitale_eur`, regola di Biro del 13/12);
- **carry col broker** (FX spot): l'euro o la valuta presa in prestito costa benchmark + `spread_prestito_pp`, la
  liquidità rende benchmark − `spread_deposito_pp` solo oltre la soglia senza interessi. Per i future sui cambi il
  carry è quello dei benchmark (punti forward); per i future sulle materie non è misurato (roll).

Funzioni pure: i test le provano senza rete. Le idee già scritte nei file passati non si toccano.
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

PREDEFINITI = {"capitale_eur": 15000, "leva_max": 2.0, "spread_prestito_pp": 1.5, "spread_deposito_pp": 0.5,
               "soglie_senza_interessi": {}, "file_strumenti": "config/strumenti_ue_macro.yaml"}


def parametri(config) -> dict | None:
    """Parametri del conto con la mappa degli strumenti caricata; None se `conto_ue` manca in config/desk.yaml."""
    dati = (config.dati.get("conto_ue") if config is not None else None)
    if not dati:
        return None
    p = {**PREDEFINITI, **dati}
    f = config.radice / p["file_strumenti"]
    p["strumenti"] = ((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("strumenti") or {}) if f.exists() else {}
    return p


def _eur(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def dimensiona(idea: dict, conto: dict, perdita_max: float, eurusd: float | None) -> dict:
    """Strumento, quantità, nozionale, leva e perdita allo stop in euro della prima scelta che sta nei limiti."""
    lato, x, stop = idea["lato"], float(idea["ingresso"]), float(idea["stop"])
    tetto = conto["leva_max"] * conto["capitale_eur"]
    scelte = conto.get("strumenti", {}).get(idea["ticker"]) or []
    if not scelte:
        return {"realizzabile": False, "motivo": "nessuno strumento UE in mappa per questo simbolo"}
    stop_frac = abs(x - stop) / x
    scarti = []
    for s in scelte:
        if s.get("solo_long") and lato != "long":
            scarti.append(f"{s['nome']}: solo long")
            continue
        if s["tipo"] == "future":
            if not eurusd:
                scarti.append(f"{s['nome']}: manca il cambio euro/dollaro")
                continue
            valore = s["unita"] * x / eurusd               # euro a contratto (prezzo in dollari)
            perdita = s["unita"] * abs(x - stop) / eurusd  # euro allo stop a contratto
            n = math.floor(min(perdita_max / perdita, tetto / valore) + 1e-9)
            if n < 1:
                scarti.append(f"{s['nome']}: 1 contratto perde {_eur(perdita)} € allo stop e vale {_eur(valore)} €")
                continue
            return {"realizzabile": True, "strumento": s["nome"], "breve": s.get("breve"), "tipo": "future", "quantita": n,
                    "nozionale_eur": round(n * valore), "leva": round(n * valore / conto["capitale_eur"], 2),
                    "perdita_stop_eur": round(n * perdita), "scartati": scarti}
        nozionale = min(perdita_max / stop_frac, tetto)
        return {"realizzabile": True, "strumento": s["nome"], "breve": s.get("breve"), "tipo": s["tipo"], "quantita": None,
                "nozionale_eur": int(round(nozionale, -2)) if nozionale >= 1000 else int(round(nozionale)),
                "leva": round(nozionale / conto["capitale_eur"], 2),
                "perdita_stop_eur": round(nozionale * stop_frac), "scartati": scarti}
    return {"realizzabile": False, "motivo": "; ".join(scarti)}


def carry_spot_pp(verso_euro: int, tasso_eur: float, tasso_valuta: float, nozionale_eur: float, valuta: str,
                  cambio: float, conto: dict) -> float:
    """Carry annuo in punti % del nozionale di una posizione FX spot su IBKR (positivo = guadagno).

    `verso_euro` +1 = euro comprato (si prende in prestito la valuta), −1 = euro venduto (si prende in prestito l'euro).
    `cambio` = unità di valuta per 1 euro. La liquidità rende solo oltre la soglia, al benchmark meno lo spread."""
    sp, sd = conto["spread_prestito_pp"], conto["spread_deposito_pp"]
    soglie = conto.get("soglie_senza_interessi") or {}
    if verso_euro > 0:
        costo = (tasso_valuta + sp) * nozionale_eur
        resa = max(tasso_eur - sd, 0) * max(nozionale_eur - soglie.get("EUR", 0), 0)
    else:
        costo = (tasso_eur + sp) * nozionale_eur
        resa = max(tasso_valuta - sd, 0) * max(nozionale_eur - soglie.get(valuta, 0) / cambio, 0)
    return round((resa - costo) / nozionale_eur, 2)


def arricchisci(idee: list[dict], conto: dict | None, perdita_max: float, eurusd: float | None,
                quadro_fx: dict | None = None, orizzonte_giorni: int = 60) -> list[dict]:
    """Aggiunge a ogni idea `strumento_ue` (testo) e `ue` (dimensione, leva, perdita, carry col broker, avvisi); porta
    `nozionale_eur` sotto il tetto della leva. Senza `conto` le idee restano come sono."""
    if not conto:
        return idee
    for i in idee:
        if i.get("unita") == "pp" or "/" in i.get("ticker", ""):
            i["ue"] = {"realizzabile": None, "motivo": "idee di curva e di rapporto: dimensione non calcolata"}
            continue
        d = dimensiona(i, conto, perdita_max, eurusd)
        avvisi = []
        if d.get("realizzabile"):
            q = d.get("quantita")
            i["strumento_ue"] = d["strumento"] + (f", {q} contratt{'o' if q == 1 else 'i'}" if q else
                                                  f", nozionale {_eur(d['nozionale_eur'])} €")
            if i.get("nozionale_eur") and i["nozionale_eur"] > d["nozionale_eur"] * 1.02:
                perche = "contratti interi" if d["tipo"] == "future" else f"tetto di leva {conto['leva_max']:g}×"
                avvisi.append(f"nozionale da {_eur(i['nozionale_eur'])} € a {_eur(d['nozionale_eur'])} € ({perche})")
                i["nozionale_eur"] = d["nozionale_eur"]
            c = (quadro_fx or {}).get(i.get("coppia", "")[3:]) if quadro_fx else None
            if c and c.get("tasso_eur") and c.get("tasso_valuta"):
                verso = 1 if i["lato"] == "long" else -1
                bench = verso * (c["tasso_eur"]["valore"] - c["tasso_valuta"]["valore"])
                if d["tipo"] == "spot":
                    carry = carry_spot_pp(verso, c["tasso_eur"]["valore"], c["tasso_valuta"]["valore"],
                                          d["nozionale_eur"], c["coppia"][3:], c["valore"], conto)
                else:
                    carry = round(bench, 2)
                d["carry_benchmark_pp"], d["carry_broker_pp"] = round(bench, 2), carry
                d["mantenimento_eur"] = round(carry / 100 * d["nozionale_eur"] * orizzonte_giorni / 365)
                if bench > 0 and carry < 0:
                    avvisi.append(f"il carry a favore dei benchmark ({bench:+.2f} pp) diventa {carry:+.2f} pp con le "
                                  "tariffe del broker".replace(".", ","))
        else:
            i["strumento_ue"] = None
            avvisi.append(f"non realizzabile su un conto da {_eur(conto['capitale_eur'])} €: {d['motivo']}")
        d["avvisi"] = avvisi
        i["ue"] = d
    return idee
