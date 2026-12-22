"""Ampiezza e struttura del mercato: quanto è largo il movimento sotto l'indice, e come si muovono gli asset tra loro.

- **ampiezza** sui titoli dell'S&P 500 (elenco pubblico del progetto open data `datasets/s-and-p-500-companies`):
  quota sopra le medie a 50 e 200 sedute, nuovi massimi e minimi a 52 settimane, avanzate contro discese del giorno
  e linea cumulata a 20 sedute, dispersione (deviazione standard dei rendimenti a 20 sedute tra i titoli);
- **correlazioni** a 60 sedute: azioni-Treasury (positiva = i bond non proteggono), azioni-oro, azioni-dollaro,
  azioni-bitcoin, e correlazione media tra gli 11 ETF settoriali (alta = mercato guidato dal macro, non dai titoli).

Il semaforo (sana, neutra, debole) affianca il regime del cockpit e il semaforo macro. Regole pure su tabelle di
chiusure; la rete è in `scarica_*` (Yahoo via yfinance). Il segnale ha ticker SPY, così la pagella dei sensori lo misura.
"""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import date, datetime, timezone
from statistics import mean, pstdev
from typing import Any, Callable
from urllib.request import Request, urlopen

from .alternativi import UA_PREDEFINITO
from .config import Config

ELENCO_SP500 = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
SETTORI = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLU", "XLY", "XLP", "XLB", "XLRE", "XLC"]
ASSET = {"TLT": "Treasury lunghi", "GLD": "oro", "UUP": "dollaro", "BTC-USD": "bitcoin", "HYG": "high yield"}

PREDEFINITI: dict[str, Any] = {
    "sana_sopra_200": 60.0, "debole_sopra_200": 40.0,
    "vicino_massimi_pct": 3.0, "divergenza_sopra_50": 50.0,
    "soglia_corr_bond": 0.3, "soglia_corr_settori": 0.75,
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("ampiezza") or {})}


# ---------------------------------------------------------------- calcoli puri

def _ritorni(serie: list[float]) -> list[float]:
    return [serie[i] / serie[i - 1] - 1 for i in range(1, len(serie)) if serie[i - 1]]


def correlazione(a: list[float], b: list[float]) -> float | None:
    n = min(len(a), len(b))
    a, b = a[-n:], b[-n:]
    if n < 20:
        return None
    ma, mb = mean(a), mean(b)
    sa, sb = pstdev(a), pstdev(b)
    if not sa or not sb:
        return None
    return round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (n * sa * sb), 2)


def ampiezza(titoli: dict[str, list[float]]) -> dict:
    """`titoli`: ticker -> chiusure in ordine (almeno 200 sedute per la media lunga, 252 per i massimi)."""
    sopra50 = sopra200 = n50 = n200 = massimi = minimi = n252 = su = giu = 0
    ad_20, rend20 = [0] * 20, []
    for serie in titoli.values():
        serie = [x for x in serie if x is not None and math.isfinite(x)]
        if len(serie) < 21:
            continue
        ultimo = serie[-1]
        if len(serie) >= 50:
            n50 += 1
            sopra50 += ultimo > mean(serie[-50:])
        if len(serie) >= 200:
            n200 += 1
            sopra200 += ultimo > mean(serie[-200:])
        if len(serie) >= 252:
            n252 += 1
            finestra = serie[-252:]
            massimi += ultimo >= max(finestra)
            minimi += ultimo <= min(finestra)
        su += serie[-1] > serie[-2]
        giu += serie[-1] < serie[-2]
        for i in range(20):
            d = serie[-20 + i] - serie[-21 + i]
            ad_20[i] += (d > 0) - (d < 0)
        rend20.append(100 * (serie[-1] / serie[-21] - 1))
    return {"titoli": len(titoli),
            "sopra_50_pct": round(100 * sopra50 / n50, 1) if n50 else None,
            "sopra_200_pct": round(100 * sopra200 / n200, 1) if n200 else None,
            "nuovi_massimi": massimi, "nuovi_minimi": minimi, "con_storia_52s": n252,
            "avanzate": su, "discese": giu, "linea_ad_20": sum(ad_20),
            "dispersione_20_pct": round(pstdev(rend20), 1) if len(rend20) > 1 else None}


def correlazioni(chiusure: dict[str, list[float]]) -> dict:
    """Correlazioni dei rendimenti giornalieri a 60 sedute."""
    r = {t: _ritorni(s[-61:]) for t, s in chiusure.items() if len(s) >= 61}
    spy = r.get("SPY")
    uscita: dict[str, Any] = {"con_spy": {}}
    if spy:
        for t in ASSET:
            if t in r:
                uscita["con_spy"][t] = correlazione(spy, r[t])
    coppie = [correlazione(r[a], r[b]) for i, a in enumerate(SETTORI) for b in SETTORI[i + 1:] if a in r and b in r]
    coppie = [c for c in coppie if c is not None]
    uscita["media_settori"] = round(mean(coppie), 2) if coppie else None
    return uscita


def semaforo(a: dict, c: dict, spy: list[float], p: dict | None = None) -> dict:
    p = {**PREDEFINITI, **(p or {})}
    motivi, punti = [], 0
    s200 = a.get("sopra_200_pct")
    if s200 is not None:
        if s200 >= p["sana_sopra_200"]:
            punti += 1
            motivi.append(f"{s200:.0f}% dei titoli sopra la media a 200 sedute")
        elif s200 <= p["debole_sopra_200"]:
            punti -= 1
            motivi.append(f"solo {s200:.0f}% dei titoli sopra la media a 200 sedute")
    if a["nuovi_massimi"] or a["nuovi_minimi"]:
        if a["nuovi_minimi"] > 2 * max(a["nuovi_massimi"], 1):
            punti -= 1
            motivi.append(f"nuovi minimi ({a['nuovi_minimi']}) molto più dei massimi ({a['nuovi_massimi']})")
        elif a["nuovi_massimi"] > 2 * max(a["nuovi_minimi"], 1):
            punti += 1
            motivi.append(f"nuovi massimi ({a['nuovi_massimi']}) molto più dei minimi ({a['nuovi_minimi']})")
    if len(spy) >= 252 and a.get("sopra_50_pct") is not None:
        distanza = 100 * (1 - spy[-1] / max(spy[-252:]))
        if distanza <= p["vicino_massimi_pct"] and a["sopra_50_pct"] < p["divergenza_sopra_50"]:
            punti -= 1
            motivi.append(f"divergenza: S&P a {distanza:.1f}% dai massimi ma solo {a['sopra_50_pct']:.0f}% dei "
                          f"titoli sopra la media a 50 sedute (rialzo stretto)")
    if (cb := c.get("con_spy", {}).get("TLT")) is not None and cb >= p["soglia_corr_bond"]:
        motivi.append(f"azioni e Treasury lunghi si muovono insieme (correlazione {cb:+.2f}): i bond non proteggono")
    if (cs := c.get("media_settori")) is not None and cs >= p["soglia_corr_settori"]:
        motivi.append(f"settori molto correlati tra loro ({cs:.2f}): comanda il macro, poco spazio per la scelta dei titoli")
    stato = "sana" if punti >= 2 else ("debole" if punti <= -1 else "neutra")
    return {"stato": stato, "punteggio": punti, "motivi": motivi}


def segnali(s: dict, precedente: dict | None) -> list[dict]:
    """Un segnale quando il semaforo cambia stato rispetto all'ultimo file archiviato."""
    if not precedente or precedente.get("stato") == s["stato"]:
        return []
    tipo = {"sana": "ampiezza_sana", "debole": "ampiezza_debole"}.get(s["stato"], "ampiezza_neutra")
    return [{"ticker": "SPY", "tipo": tipo, "forza": "media",
             "messaggio": f"Ampiezza del mercato passata da {precedente.get('stato')} a {s['stato']}: "
                          + "; ".join(s["motivi"][:2])}]


# ---------------------------------------------------------------- rete e insieme

def _elenco(http: Callable[[str], bytes] | None = None) -> list[str]:
    testo = (http or (lambda u: urlopen(Request(u, headers={"User-Agent": UA_PREDEFINITO}), timeout=20).read()))(
        ELENCO_SP500).decode("utf-8")
    return [r["Symbol"].replace(".", "-") for r in csv.DictReader(io.StringIO(testo)) if r.get("Symbol")]


def scarica_chiusure(tickers: list[str]) -> dict[str, list[float]]:
    import yfinance as yf

    tabella = yf.download(sorted(set(tickers)), period="14mo", auto_adjust=True, progress=False, threads=True)["Close"]
    return {t: [float(x) for x in tabella[t].dropna().tolist()] for t in tabella.columns}


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    cartella = config.cartella_dati / "ampiezza"
    esito: dict[str, Any] = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "errori": {}}
    try:
        elenco = _elenco()
    except Exception as e:  # noqa: BLE001
        elenco = []
        esito["errori"]["elenco_sp500"] = f"{type(e).__name__}: {e}"[:200]
    chiusure = scarica_chiusure(elenco + SETTORI + list(ASSET) + ["SPY"])
    esito["ampiezza"] = ampiezza({t: s for t, s in chiusure.items() if t in set(elenco)})
    esito["correlazioni"] = correlazioni(chiusure)
    esito["semaforo"] = semaforo(esito["ampiezza"], esito["correlazioni"], chiusure.get("SPY", []), p)
    precedenti = sorted(f for f in cartella.glob("????-??-??.json") if f.stem < oggi.isoformat()) \
        if cartella.is_dir() else []
    try:
        prima = json.loads(precedenti[-1].read_text(encoding="utf-8")).get("semaforo") if precedenti else None
    except (ValueError, OSError):
        prima = None
    esito["segnali"] = segnali(esito["semaforo"], prima)
    if scrivi:
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def in_markdown(e: dict) -> str:
    a, c, s = e["ampiezza"], e["correlazioni"], e["semaforo"]
    r = [f"# Ampiezza e struttura del mercato del {e['data']}", "",
         f"S&P 500 ({a['titoli']} titoli, prezzi Yahoo). **Semaforo: {s['stato']}**"]
    r += [f"- {m}" for m in s["motivi"]] or ["- niente oltre le soglie"]
    r += ["", "## Ampiezza",
          f"- Sopra la media a 50 sedute: {a['sopra_50_pct']}%; a 200 sedute: {a['sopra_200_pct']}%",
          f"- Nuovi massimi a 52 settimane: {a['nuovi_massimi']}; nuovi minimi: {a['nuovi_minimi']}",
          f"- Ultima seduta: {a['avanzate']} in rialzo, {a['discese']} in ribasso; linea avanzate-discese a 20 sedute "
          f"{a['linea_ad_20']:+d}",
          f"- Dispersione dei rendimenti a 20 sedute: {a['dispersione_20_pct']} punti"]
    r += ["", "## Correlazioni a 60 sedute con l'S&P 500"]
    r += [f"- {ASSET[t]}: {v:+.2f}" for t, v in c["con_spy"].items() if v is not None]
    if c.get("media_settori") is not None:
        r.append(f"- Correlazione media tra gli 11 settori: {c['media_settori']:.2f}")
    if e["segnali"]:
        r += ["", "## Segnali"] + [f"- {x['messaggio']}" for x in e["segnali"]]
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
