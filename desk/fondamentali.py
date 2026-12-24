"""Fondamentali di tutti i titoli dell'elenco pubblico (B-265): nome, settore, multipli, consenso, da Yahoo.

`raccogli` gira ogni mattina nel repo pubblico dentro `desk mattino-pubblico` e scrive un solo file,
`dati/fondamentali/ultimo.json`. Il privato lo riporta e `societa.dal_pubblico` ne ricava le schede delle società con
una tesi. Un titolo che oggi non risponde tiene la scheda di prima con la sua data.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from typing import Callable

from .config import Config

# campo di Yahoo -> nome nel desk. Solo dati della società, nessun dato del book di Biro.
CAMPI = {
    "shortName": "nome", "longName": "nome_lungo", "sector": "settore", "industry": "industria",
    "country": "paese", "currency": "valuta", "quoteType": "tipo",
    "financialCurrency": "valuta_bilancio", "regularMarketTime": "data_quotazione",
    "marketCap": "capitalizzazione", "enterpriseValue": "valore_impresa",
    "trailingPE": "pe", "forwardPE": "pe_forward", "priceToSalesTrailing12Months": "ps",
    "enterpriseToEbitda": "ev_ebitda", "priceToBook": "pb", "pegRatio": "peg",
    "totalRevenue": "ricavi", "revenueGrowth": "crescita_ricavi", "earningsGrowth": "crescita_utili",
    "grossMargins": "margine_lordo", "operatingMargins": "margine_operativo", "profitMargins": "margine_netto",
    "freeCashflow": "free_cash_flow", "totalCash": "cassa", "totalDebt": "debito",
    "returnOnEquity": "roe", "beta": "beta", "dividendYield": "rendimento_dividendo",
    "fiftyTwoWeekHigh": "massimo_52s", "fiftyTwoWeekLow": "minimo_52s",
    "targetMeanPrice": "obiettivo_medio_analisti", "targetHighPrice": "obiettivo_alto_analisti",
    "targetLowPrice": "obiettivo_basso_analisti", "recommendationKey": "consiglio_analisti",
    "numberOfAnalystOpinions": "numero_analisti", "shortPercentOfFloat": "short_flottante",
    "heldPercentInsiders": "quota_insider", "heldPercentInstitutions": "quota_istituzionali",
    "sharesOutstanding": "azioni", "earningsTimestamp": "prossima_trimestrale",
}


def _numero(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def estrai(ticker: str, info: dict, storia: list, oggi: date) -> dict:
    """Riduce `info` e la storia dei prezzi di Yahoo al formato del desk (funzione pura, testata)."""
    scheda: dict = {"ticker": ticker, "data": oggi.isoformat()}
    for chiave, nome in CAMPI.items():
        v = (info or {}).get(chiave)
        if nome in {"prossima_trimestrale", "data_quotazione"}:
            n = _numero(v)
            v = datetime.fromtimestamp(n, tz=timezone.utc).date().isoformat() if n else None
        elif not isinstance(v, str):
            v = _numero(v)
        if v not in (None, "", "Infinity", "-Infinity", "NaN"):  # Yahoo a volte scrive così un P/E senza utili
            scheda[nome] = v
    prezzi = []
    for giorno, chiusura in storia or []:
        c = _numero(chiusura)
        if c and c > 0:
            prezzi.append([str(giorno)[:10], round(c, 4)])
    scheda["prezzi"] = sorted(prezzi)
    if "data_quotazione" not in scheda and prezzi:
        scheda["data_quotazione"] = scheda["prezzi"][-1][0]
    return scheda


def _info_yahoo(ticker: str) -> dict:  # pragma: no cover - rete
    import yfinance as yf

    return yf.Ticker(ticker).info or {}


def leggi(config: Config) -> dict:
    try:
        esito = json.loads((config.cartella_dati / "fondamentali" / "ultimo.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return esito if isinstance(esito, dict) and isinstance(esito.get("schede"), dict) else {}


_SOTTOUNITA = {"GBp": "GBP", "GBX": "GBP", "ILA": "ILS", "ZAc": "ZAR"}  # come in hub/backend/prezzi.py


def cambi(config: Config) -> list[str]:
    """I cambi contro euro delle valute di prezzo e di bilancio dei titoli raccolti: li usano DCF e multipli dell'Hub."""
    valute = {_SOTTOUNITA.get(v, v) for s in (leggi(config).get("schede") or {}).values()
              for v in (s.get("valuta"), s.get("valuta_bilancio")) if v}
    return sorted(f"EUR{v}=X" for v in valute - {"EUR"})


def raccogli(config: Config, oggi: date | None = None, simboli: list[str] | None = None,
             scarica: Callable[[str], dict] = _info_yahoo) -> dict:
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli
    from .stime import titoli

    oggi = oggi or date.today()
    prima, schede, errori = leggi(config).get("schede") or {}, {}, {}
    nuove = 0
    for t in titoli(simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)):
        try:
            info = scarica(t)
            if not (info.get("shortName") or info.get("longName")):
                raise ValueError("nessun dato")
        except Exception as e:  # noqa: BLE001 - la fonte gratuita a volte fallisce
            errori[t] = f"{type(e).__name__}: {e}"[:200]
            if t in prima:
                schede[t] = prima[t]
            continue
        s = estrai(t, info, [], oggi)
        s.pop("prezzi")
        schede[t], nuove = s, nuove + 1
    if not nuove:  # l'ultimo file buono resta dov'è
        raise ValueError(f"nessun fondamentale scaricato ({len(errori)} errori, es. {next(iter(errori.values()), '-')})")
    esito = {"data": oggi.isoformat(), "fonte": "Yahoo Finance", "schede": schede, "errori": errori}
    f = config.cartella_dati / "fondamentali" / "ultimo.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(esito, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    return esito
