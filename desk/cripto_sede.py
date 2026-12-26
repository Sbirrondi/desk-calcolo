"""Vendite forzate nelle cripto rifatte sui prezzi dei perpetui di Kraken, una borsa aperta agli italiani.

Controllo e soglie scritti prima in `analisi/claude/2026-12-25-cripto-crolli-kraken-regola.md`. Candele pubbliche dell'API dei grafici
di Kraken Futures, una richiesta al secondo. Nel repo vanno solo i risultati aggregati, mai i prezzi.
Uso: `python -m desk.cripto_sede --elenco` (solo i nomi) oppure `python -m desk.cripto_sede`. I test usano prezzi finti.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

from desk.cripto_regola import COSTO, SENZA_FUNDING, ordini, per_anno, periodo, scelti, senza_leva

BASE = "https://futures.kraken.com/api/charts/v1/trade"
FILE = Path("dati/backtest/cripto_kraken.json")
FINE = "2026-11-30"
CROLLO = "2025-10-10"
MEDIO_MIN, ANNUO_MIN, T_MIN, ORDINI_MIN, GIORNI_MIN = 0.012, 0.075, 1.5, 300, 60
# Valute, metalli, materie prime, monete stabili, indici, azioni, ETF e società non quotate: elenco letto il 25/12/2026 prima dei risultati.
ESCLUSI = set("EUR GBP AUD CAD CHF JPY PAXG XAUT XAU XAG USDC USDT EURC DAI PYUSD USDE USDS USD1 USDG RLUSD TUSD FDUSD "
              "XCU BRENTOIL WTIOIL NATGAS US100 DEFI AAPLX AMZNX COINX CRCLX GOOGLX HOODX METAX MSTRX NVDAX TSLAX SPYX QQQX GLDX SPCXX "
              "OPENAIX ANTHROPICX MOONSHOTX OURAX AMD INTC MRVL MU NBIS PLTR SNDK SAMSUNG SKHY SOXL SOXS EWY EWZ".split())


def gettoni(mercati: list[str], fuori: set[str] = frozenset()) -> list[str]:
    nomi = {m[3:-3] for m in mercati if m.startswith("PF_") and m.endswith("USD")}
    return sorted(nomi - ESCLUSI - set(fuori))


def tabella(candele: list[dict], fine: str = FINE) -> pd.DataFrame:
    d = pd.DataFrame([{"t": int(c["time"])} | {k: float(c[k]) for k in ("open", "low", "close", "volume")} for c in candele],
                     columns=["t", "open", "low", "close", "volume"])
    d.index = pd.to_datetime(d.pop("t"), unit="ms")
    d = d[~d.index.duplicated()].sort_index()
    d["valore"] = d.pop("volume") * d["close"]                             # il volume è in gettoni
    return d[d.index <= pd.Timestamp(fine)].astype(float)


def giudizio(righe: list[dict], dal: str, al: str = FINE) -> dict:
    puliti = senza_leva(righe)
    s = periodo(puliti, dal, al)
    crollo = [r for r in puliti if r["giorno"] == CROLLO]
    motivi = []
    if not s["ordini"] or s["medio"] < MEDIO_MIN:
        motivi.append(f"netto medio per ordine {s['medio'] or 0:.2%}, sotto {MEDIO_MIN:.1%}")
    if s["annuo"] < ANNUO_MIN:
        motivi.append(f"{s['annuo']:.1%} l'anno, sotto {ANNUO_MIN:.1%}")
    if s["t"] < T_MIN:
        motivi.append(f"t {s['t']}, sotto {T_MIN}")
    if not crollo:
        motivi.append(f"nessun ordine eseguito il {CROLLO}")
    pochi = s["ordini"] < ORDINI_MIN or s["giorni"] < GIORNI_MIN
    esito = "non decidibile" if pochi else "da seguire su carta" if not motivi else "chiusa"
    return s | {"esito": esito, "motivi": motivi, "costi_doppi": periodo(puliti, dal, al, "netto_costi_doppi"), "per_anno": per_anno(puliti, dal, al),
                "crollo_10_ottobre_2025": {"ordini": len(crollo), "medio": round(sum(r["netto"] for r in crollo) / len(crollo), 4) if crollo else None}}


# ---------------------------------------------------------------- dati (rete)
def _json(url: str):
    for giro in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "desk-calcolo"}), timeout=60) as r:
                return json.loads(r.read())
        except OSError:
            if giro == 4:
                raise
            time.sleep(5 * (giro + 1))


def candele(nome: str) -> list[dict]:
    fuori, dal, fino = [], int(pd.Timestamp("2022-01-01").timestamp()), int(pd.Timestamp(FINE).timestamp())
    while True:
        x = _json(f"{BASE}/PF_{nome}USD/1d?from={dal}&to={fino}")
        time.sleep(1)
        nuove = [c for c in x.get("candles", []) if not fuori or c["time"] > fuori[-1]["time"]]
        fuori += nuove
        if not x.get("more_candles") or not nuove:
            return fuori
        dal = int(nuove[-1]["time"]) // 1000 + 86400


def main(argomenti: list[str]) -> None:
    fuori = {a for a in argomenti if not a.startswith("--")}
    nomi = gettoni(_json(BASE), fuori)
    print(len(nomi), " ".join(nomi))
    if "--elenco" in argomenti:
        return
    serie = {n: t for n in nomi if len(t := tabella(candele(n)))}
    posti = scelti(serie)
    vuoti, giorni = [n for n in nomi if n not in serie], {n: len(v) for n, v in posti.items() if v}
    print("senza candele:", len(vuoti), " ".join(vuoti))
    print("giorni fra i primi 30:", " ".join(f"{n}={g}" for n, g in sorted(giorni.items(), key=lambda x: -x[1])))
    primi = sorted(g for v in posti.values() for g in v)
    dal = str(primi[0].date())
    righe = [{"simbolo": n} | r for n, k in serie.items() for r in ordini(k, SENZA_FUNDING, posti.get(n, {}), pd.Timestamp(FINE))]
    finiti = sum(k[k["valore"] > 0].index[-1] < pd.Timestamp(FINE) - pd.Timedelta(days=7) for k in serie.values() if (k["valore"] > 0).any())
    s = giudizio(righe, dal) | {"dal": dal, "al": FINE, "contratti": len(serie), "contratti_chiusi_nell_archivio": int(finiti), "costo": COSTO,
                                "ordini_messi": len(primi), "fonte": "Kraken Futures, API pubblica dei grafici"}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
