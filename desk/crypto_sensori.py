"""Sensori crypto gratuiti per ETH e quattro miner quotati (CLSK, CIFR, MARA, WULF).

- **derivati**: funding e open interest dei perpetui BTC ed ETH da OKX (API pubblica), con Deribit come riserva.
  Funding annualizzato alto = leva lunga affollata; negativo = posizionamento corto.
- **miner**: hashprice (ricavo in dollari per PH/s al giorno), hashrate e prossimo aggiustamento di difficoltà da
  mempool.space. L'hashprice in calo stringe i margini dei miner.
- **umore**: Fear & Greed crypto di alternative.me.
- I **flussi degli ETF spot** BTC/ETH non hanno un'API gratuita affidabile: li legge il brief con la skill `cryptoetf`.

Semaforo: surriscaldato, neutro o capitolazione. I segnali con un titolo (miner, ETH-USD) entrano nella pagella dei
sensori. Regole pure; la rete è nelle funzioni `scarica_*`. Una fonte che cade non ferma le altre.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable
from urllib.request import Request, urlopen

from .alternativi import UA_PREDEFINITO
from .config import Config

OKX_FUNDING = "https://www.okx.com/api/v5/public/funding-rate?instId={coin}-USDT-SWAP"
OKX_OI = "https://www.okx.com/api/v5/public/open-interest?instType=SWAP&instId={coin}-USDT-SWAP"
DERIBIT = "https://www.deribit.com/api/v2/public/get_book_summary_by_instrument?instrument_name={coin}-PERPETUAL"
MEMPOOL = "https://mempool.space/api"
FNG = "https://api.alternative.me/fng/?limit=31"

SUSSIDIO_BTC = 3.125  # premio per blocco dall'halving di aprile 2024
MINER = ["CLSK", "CIFR", "MARA", "WULF"]

PREDEFINITI: dict[str, Any] = {
    "funding_alto_annuo_pct": 30.0,
    "funding_basso_annuo_pct": 0.0,
    "fng_alto": 75, "fng_basso": 25,
    "soglia_hashprice_20g_pct": 15.0,
    "soglia_difficolta_pct": 5.0,
    "soglia_oi_7g_pct": 20.0,
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("crypto_sensori") or {})}


def _http(url: str) -> Any:
    with urlopen(Request(url, headers={"User-Agent": UA_PREDEFINITO, "Accept": "application/json"}), timeout=20) as r:
        return json.loads(r.read(5_000_000))


# ---------------------------------------------------------------- derivati

def funding_okx(dati_funding: dict, dati_oi: dict) -> dict:
    f = float(dati_funding["data"][0]["fundingRate"])  # per 8 ore
    oi = float(dati_oi["data"][0].get("oiUsd") or dati_oi["data"][0].get("oiCcy") or 0)
    return {"fonte": "OKX", "funding_8h_pct": round(100 * f, 4), "funding_annuo_pct": round(100 * f * 3 * 365, 1),
            "oi_usd": round(oi)}


def funding_deribit(dati: dict) -> dict:
    r = dati["result"][0]
    f = float(r.get("funding_8h") or 0)
    return {"fonte": "Deribit", "funding_8h_pct": round(100 * f, 4), "funding_annuo_pct": round(100 * f * 3 * 365, 1),
            "oi_usd": round(float(r.get("open_interest") or 0))}  # sui perpetui Deribit l'OI è in dollari


def scarica_derivati(http: Callable[[str], Any] = _http) -> tuple[dict, dict]:
    uscita, errori = {}, {}
    for coin in ("BTC", "ETH"):
        try:
            uscita[coin] = funding_okx(http(OKX_FUNDING.format(coin=coin)), http(OKX_OI.format(coin=coin)))
        except Exception as e:  # noqa: BLE001
            try:
                uscita[coin] = funding_deribit(http(DERIBIT.format(coin=coin)))
            except Exception as e2:  # noqa: BLE001
                errori[f"derivati_{coin}"] = f"OKX {type(e).__name__}; Deribit {type(e2).__name__}: {e2}"[:200]
    return uscita, errori


# ---------------------------------------------------------------- miner

def hashprice(ricompensa_btc_giorno: float, prezzo_usd: float, hashrate_hs: float) -> float:
    """Dollari al giorno per PH/s."""
    return ricompensa_btc_giorno * prezzo_usd / (hashrate_hs / 1e15)


def miner(reward: dict, hashrate: dict, aggiustamento: dict, prezzi: dict, prezzo_20g: float | None) -> dict:
    """Da mempool.space: reward-stats/144, mining/hashrate/1m, difficulty-adjustment, prices, historical-price."""
    blocchi = 144
    premio_medio = (int(reward["totalReward"]) / 1e8) / blocchi  # sussidio più commissioni, per blocco
    commissioni = (int(reward["totalFee"]) / 1e8) / blocchi
    giorno = premio_medio * blocchi
    attuale = float(hashrate["currentHashrate"])
    serie = sorted(hashrate.get("hashrates") or [], key=lambda x: x["timestamp"])
    prezzo = float(prezzi["USD"])
    hp = hashprice(giorno, prezzo, attuale)
    esito = {"prezzo_btc": prezzo, "hashrate_ehs": round(attuale / 1e18, 1), "hashprice_usd_ph_giorno": round(hp, 2),
             "commissioni_quota_pct": round(100 * commissioni / premio_medio, 1),
             "prossimo_aggiustamento_pct": round(float(aggiustamento.get("difficultyChange") or 0), 2),
             "blocchi_all_aggiustamento": aggiustamento.get("remainingBlocks"),
             "hashprice_20g": None, "var_hashprice_20g_pct": None}
    if serie and prezzo_20g:
        limite = serie[-1]["timestamp"] - 20 * 86400
        prima = [x for x in serie if x["timestamp"] <= limite]
        if prima:
            hp20 = hashprice(giorno, prezzo_20g, float(prima[-1]["avgHashrate"]))  # stesse commissioni di oggi
            esito["hashprice_20g"] = round(hp20, 2)
            esito["var_hashprice_20g_pct"] = round(100 * (hp / hp20 - 1), 1)
    return esito


def scarica_miner(oggi: date, http: Callable[[str], Any] = _http) -> dict:
    t20 = int(datetime.combine(oggi - timedelta(days=20), datetime.min.time(), timezone.utc).timestamp())
    storico = http(f"{MEMPOOL}/v1/historical-price?currency=USD&timestamp={t20}")
    prezzo_20g = float(storico["prices"][0]["USD"]) if storico.get("prices") else None
    return miner(http(f"{MEMPOOL}/v1/mining/reward-stats/144"), http(f"{MEMPOOL}/v1/mining/hashrate/1m"),
                 http(f"{MEMPOOL}/v1/difficulty-adjustment"), http(f"{MEMPOOL}/v1/prices"), prezzo_20g)


# ---------------------------------------------------------------- umore e semaforo

def fear_greed(dati: dict) -> dict:
    v = [int(x["value"]) for x in dati.get("data", [])]
    return {"oggi": v[0] if v else None, "7g_fa": v[7] if len(v) > 7 else None, "30g_fa": v[30] if len(v) > 30 else None,
            "etichetta": dati["data"][0].get("value_classification") if v else None}


def semaforo(derivati: dict, fng: dict, p: dict | None = None) -> dict:
    p = {**PREDEFINITI, **(p or {})}
    motivi, caldo, freddo = [], 0, 0
    for coin, d in derivati.items():
        if d["funding_annuo_pct"] >= p["funding_alto_annuo_pct"]:
            caldo += 1
            motivi.append(f"funding {coin} {d['funding_annuo_pct']:.0f}% annuo: leva lunga affollata")
        elif d["funding_annuo_pct"] < p["funding_basso_annuo_pct"]:
            freddo += 1
            motivi.append(f"funding {coin} negativo ({d['funding_annuo_pct']:.0f}% annuo): pagano i corti")
    if (v := fng.get("oggi")) is not None:
        if v >= p["fng_alto"]:
            caldo += 1
            motivi.append(f"Fear & Greed {v} ({fng.get('etichetta')})")
        elif v <= p["fng_basso"]:
            freddo += 1
            motivi.append(f"Fear & Greed {v} ({fng.get('etichetta')})")
    stato = "surriscaldato" if caldo >= 2 else ("capitolazione" if freddo >= 2 else "neutro")
    return {"stato": stato, "motivi": motivi}


def segnali(derivati: dict, m: dict | None, fng: dict, stato: str, oi_7g: dict[str, float],
            p: dict | None = None) -> list[dict]:
    """Segnali con un titolo, così la pagella dei sensori li misura: miner per l'hashprice, ETH-USD per il resto."""
    p = {**PREDEFINITI, **(p or {})}
    out = []
    if stato == "surriscaldato":
        out.append({"ticker": "ETH-USD", "tipo": "crypto_surriscaldato", "forza": "media",
                    "messaggio": "Crypto surriscaldate: funding alto e avidità; storicamente precede pause o correzioni"})
    elif stato == "capitolazione":
        out.append({"ticker": "ETH-USD", "tipo": "crypto_capitolazione", "forza": "media",
                    "messaggio": "Crypto in capitolazione: funding negativo e paura estrema; spesso vicino ai minimi"})
    for coin, d in derivati.items():
        prima = oi_7g.get(coin)
        if prima and d["oi_usd"] and abs(100 * (d["oi_usd"] / prima - 1)) >= p["soglia_oi_7g_pct"]:
            var = 100 * (d["oi_usd"] / prima - 1)
            out.append({"ticker": f"{coin}-USD", "tipo": "crypto_oi_in_crescita" if var > 0 else "crypto_oi_in_calo",
                        "forza": "bassa", "messaggio": f"Open interest {coin} {var:+.0f}% in 7 giorni ({d['fonte']})"})
    if m and m.get("var_hashprice_20g_pct") is not None and abs(m["var_hashprice_20g_pct"]) >= p["soglia_hashprice_20g_pct"]:
        su = m["var_hashprice_20g_pct"] > 0
        for t in MINER:
            out.append({"ticker": t, "tipo": "hashprice_in_salita" if su else "hashprice_in_calo", "forza": "media",
                        "messaggio": f"{t}: hashprice {m['var_hashprice_20g_pct']:+.0f}% in 20 giorni "
                                     f"(ora {m['hashprice_usd_ph_giorno']:.1f} $/PH/giorno): margini dei miner "
                                     f"{'in miglioramento' if su else 'sotto pressione'}"})
    if m and abs(m.get("prossimo_aggiustamento_pct") or 0) >= p["soglia_difficolta_pct"]:
        su = m["prossimo_aggiustamento_pct"] > 0
        for t in MINER:
            out.append({"ticker": t, "tipo": "difficolta_in_salita" if su else "difficolta_in_calo", "forza": "bassa",
                        "messaggio": f"{t}: prossimo aggiustamento di difficoltà stimato "
                                     f"{m['prossimo_aggiustamento_pct']:+.1f}% tra {m['blocchi_all_aggiustamento']} blocchi"})
    return out


# ---------------------------------------------------------------- insieme

def _oi_7g(cartella, oggi: date) -> dict[str, float]:
    if not cartella.is_dir():
        return {}
    file = [f for f in sorted(cartella.glob("????-??-??.json")) if f.stem <= (oggi - timedelta(days=7)).isoformat()]
    try:
        return {c: d["oi_usd"] for c, d in json.loads(file[-1].read_text(encoding="utf-8"))["derivati"].items()} \
            if file else {}
    except (ValueError, KeyError, TypeError):
        return {}


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True, http: Callable[[str], Any] = _http) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    cartella = config.cartella_dati / "crypto"
    derivati, errori = scarica_derivati(http)
    m, fng = None, {}
    try:
        m = scarica_miner(oggi, http)
    except Exception as e:  # noqa: BLE001
        errori["miner"] = f"{type(e).__name__}: {e}"[:200]
    try:
        fng = fear_greed(http(FNG))
    except Exception as e:  # noqa: BLE001
        errori["fear_greed"] = f"{type(e).__name__}: {e}"[:200]
    s = semaforo(derivati, fng, p)
    esito = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "derivati": derivati, "miner": m, "fear_greed": fng, "semaforo": s,
             "segnali": segnali(derivati, m, fng, s["stato"], _oi_7g(cartella, oggi), p), "errori": errori}
    if scrivi:
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def in_markdown(e: dict) -> str:
    s = e["semaforo"]
    r = [f"# Sensori crypto del {e['data']}", "",
         "Fonti gratuite: OKX o Deribit (perpetui), mempool.space (miner), alternative.me (Fear & Greed). I flussi "
         "degli ETF spot li aggiunge il brief con la skill cryptoetf.", "", f"**Semaforo: {s['stato']}**"]
    r += [f"- {x}" for x in s["motivi"]] or ["- niente oltre le soglie"]
    r += ["", "## Segnali"] + ([f"- {x['messaggio']}" for x in e["segnali"]] or ["- Nessun segnale oltre le soglie."])
    if e["derivati"]:
        r += ["", "## Perpetui", "", "| Moneta | Fonte | Funding 8h | Annuo | Open interest |", "|---|---|---:|---:|---:|"]
        for c, d in e["derivati"].items():
            r.append(f"| {c} | {d['fonte']} | {d['funding_8h_pct']:.4f}% | {d['funding_annuo_pct']:.1f}% | "
                     f"{d['oi_usd'] / 1e9:.2f} mld $ |")
    if m := e["miner"]:
        var = f" ({m['var_hashprice_20g_pct']:+.1f}% in 20 giorni)" if m.get("var_hashprice_20g_pct") is not None else ""
        r += ["", "## Miner (CLSK, CIFR, MARA, WULF)",
              f"- Hashprice {m['hashprice_usd_ph_giorno']:.2f} $/PH/giorno{var}; BTC {m['prezzo_btc']:,.0f} $",
              f"- Hashrate {m['hashrate_ehs']} EH/s; commissioni {m['commissioni_quota_pct']}% del premio",
              f"- Prossimo aggiustamento di difficoltà {m['prossimo_aggiustamento_pct']:+.2f}% tra "
              f"{m['blocchi_all_aggiustamento']} blocchi"]
    if (f := e["fear_greed"]) and f.get("oggi") is not None:
        r += ["", f"## Fear & Greed crypto: {f['oggi']} ({f['etichetta']}); 7 giorni fa {f['7g_fa']}, 30 giorni fa "
                  f"{f['30g_fa']}"]
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
