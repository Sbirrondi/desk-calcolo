"""Verifiche degli errori che gonfiano i backtest delle promosse (22/12/2026, richiesta del CEO).

Due controlli che il motore non fa da solo e che servono dati da Yahoo (girano nel repo pubblico, modo `verifiche`
di controllo.yml, e scrivono `dati/backtest/verifiche_backtest.json`):

1. **Prezzi sbagliati**: salti di un giorno oltre la soglia che si annullano il giorno dopo (stampe sbagliate di
   Yahoo, rettifiche fatte male). Una strategia che compra prima del salto e vende dopo li incassa come veri.
2. **Universo scelto col senno di poi**: le cinque cripto della tendenza (BTC, ETH, XRP, LTC, ADA) sono le
   sopravvissute di oggi. All'inizio della storia (10/11/2017) le prime cinque per capitalizzazione erano BTC, ETH,
   BCH, XRP, LTC (CoinMarketCap, istantanea dell'11/11/2017): ADA non era tra le prime dieci. Si rifà la stessa
   regola, con gli stessi parametri da provare, sull'universo di allora.

L'altro errore trovato il 22/12 (indici NFCI e STLFSI usati prima che esistessero) è corretto nel motore:
`fonti_quant.in_tempo_reale`. L'esecuzione alla stessa chiusura è misurata da `controllo_indipendente --entrata`.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pandas as pd

FILE = Path("dati/backtest/verifiche_backtest.json")
SOGLIA_SALTO = 0.15
CRIPTO = "2026-12-13-tendenza-cripto-cinque"
CRIPTO_ALLORA = ["BTC-USD", "ETH-USD", "BCH-USD", "XRP-USD", "LTC-USD"]  # CoinMarketCap 11/11/2017, primi 5
PROMOSSE = ["2026-12-13-filtro-200-giorni-nasdaq-leva", "2026-12-13-regime-macro-azioni", "2026-12-13-rsi2-sp500",
            "2026-12-13-settori-europa-momento", CRIPTO, "2026-12-20-settori-bassa-volatilita",
            "2026-12-20-settori-europa-bassa-volatilita", "2026-12-21-spy-volume-short-finra"]


def salti_sospetti(c: pd.DataFrame, soglia: float = SOGLIA_SALTO) -> list[dict]:
    """Giorni con |rendimento| > soglia seguiti da un movimento opposto di almeno metà soglia: prezzo sbagliato."""
    out = []
    for x in c.columns:
        r = c[x].astype(float).pct_change()
        dopo = r.shift(-1)
        sospetti = (r.abs() > soglia) & (dopo * r < 0) & (dopo.abs() > soglia / 2)
        for g in r.index[sospetti.fillna(False)]:
            out.append({"simbolo": str(x), "data": g.date().isoformat(), "salto": round(float(r[g]), 4),
                        "dopo": round(float(dopo[g]), 4)})
    return out


def con_universo(blocco: dict, universo: list[str]) -> dict:
    nuovo = copy.deepcopy(blocco)
    nuovo["universo"] = list(universo)
    return nuovo


def sintesi(esame: dict, motore: dict) -> dict:
    o, b = esame["fuori_campione"], esame["compra_e_tieni_stesso_periodo"]
    s, cb = round(float(o["sharpe"]), 2), round(float(b["sharpe"]), 2)
    return {"sharpe": s, "confronto": cb, "max_drawdown": round(float(o["max_drawdown"]), 3),
            "drawdown_confronto": round(float(b["max_drawdown"]), 3),
            "scarto_dal_motore": round(s - float(motore["sharpe"]), 2),
            "regge": bool(s >= cb - 0.1 and o["max_drawdown"] > b["max_drawdown"])}


def _blocco(scheda: str) -> dict:  # pragma: no cover - file
    import yaml

    testo = Path(f"idee/strategie/{scheda}.md").read_text(encoding="utf-8")
    return yaml.safe_load(re.search(r"```backtest\n(.*?)```", testo, re.S).group(1))


def main() -> int:  # pragma: no cover - rete, gira nelle Actions pubbliche
    from . import backtest as bt
    from . import portafogli as pf

    esito: dict = {"generato": pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M UTC"), "soglia_salto": SOGLIA_SALTO,
                   "salti": {}, "errori": {}}
    for scheda in PROMOSSE:
        try:
            b = _blocco(scheda)
            simboli = [x for x in (b.get("universo") or [b["ticker"]]) if ":" not in str(x)]
            c = pd.DataFrame({t: bt.storico_yahoo(t) for t in simboli}).sort_index()
            esito["salti"][scheda] = salti_sospetti(c)
        except Exception as e:
            esito["errori"][scheda] = f"{type(e).__name__}: {e}"[:200]
    try:
        b = _blocco(CRIPTO)
        s = pf.StrategiaMulti.da_blocco(con_universo(b, CRIPTO_ALLORA))
        esame = pf.esamina_multi(pf.carica(s), s)
        motore = json.loads(Path(f"dati/backtest/{CRIPTO}.json").read_text(encoding="utf-8"))["fuori_campione"]
        esito["cripto_universo_2017"] = {"universo": CRIPTO_ALLORA, **sintesi(esame, motore)}
    except Exception as e:
        esito["errori"]["cripto_universo_2017"] = f"{type(e).__name__}: {e}"[:200]
    FILE.write_text(json.dumps(esito, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(esito, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
