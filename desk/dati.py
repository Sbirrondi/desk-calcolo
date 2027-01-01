"""Dati di mercato. Fase 1: Yahoo Finance tramite yfinance (gratuito, senza chiave).

Tutto passa da `FonteDati`, così in futuro si potrà sostituire la fonte
(Twelve Data, IBKR, ecc.) senza toccare agenti e brief.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Protocol

log = logging.getLogger(__name__)


@dataclass
class Quotazione:
    ticker: str
    prezzo: float | None = None
    data: str | None = None          # data della chiusura usata
    var_1g_pct: float | None = None
    var_5g_pct: float | None = None
    var_1m_pct: float | None = None
    errore: str | None = None
    valuta: str | None = None        # valuta della quotazione secondo la fonte, se la dichiara (B-014)


@dataclass
class Scheda:
    ticker: str
    quotazione: Quotazione
    profilo: dict[str, Any] = field(default_factory=dict)
    notizie: list[dict[str, str]] = field(default_factory=list)
    prossima_trimestrale: str | None = None
    errore: str | None = None

    def come_dict(self) -> dict[str, Any]:
        return asdict(self)


class FonteDati(Protocol):
    def quotazioni(self, tickers: list[str]) -> dict[str, Quotazione]: ...
    def scheda(self, ticker: str) -> Scheda: ...


def _pct(nuovo: float, vecchio: float) -> float | None:
    if vecchio in (None, 0) or nuovo is None:
        return None
    return round((nuovo / vecchio - 1) * 100, 2)


CAMPI_PROFILO = [
    "longName", "sector", "industry", "country", "currency", "marketCap", "enterpriseValue",
    "trailingPE", "forwardPE", "priceToSalesTrailing12Months", "enterpriseToRevenue",
    "enterpriseToEbitda", "priceToBook", "grossMargins", "operatingMargins", "profitMargins",
    "revenueGrowth", "earningsGrowth", "freeCashflow", "totalCash", "totalDebt",
    "sharesOutstanding", "fiftyTwoWeekLow", "fiftyTwoWeekHigh", "beta",
    "targetMeanPrice", "recommendationKey", "numberOfAnalystOpinions", "longBusinessSummary",
]


def _valuta(tk: Any) -> str | None:
    try:
        v = (getattr(tk, "history_metadata", None) or {}).get("currency")
    except Exception:  # pragma: no cover - metadati assenti nelle versioni vecchie di yfinance
        return None
    return v if isinstance(v, str) and v else None


class YahooFinance:
    def chiusure(self, ticker: str, dal: date) -> dict[date, float]:  # pragma: no cover - rete
        import yfinance as yf

        from .backtest import cambio_yahoo

        storia = cambio_yahoo(ticker, yf.Ticker(ticker).history(start=dal.isoformat(), auto_adjust=False))
        return {g.date(): float(v) for g, v in storia["Close"].dropna().items()}

    def quotazioni(self, tickers: list[str]) -> dict[str, Quotazione]:
        import yfinance as yf

        from .backtest import cambio_yahoo

        risultato: dict[str, Quotazione] = {}
        for t in dict.fromkeys(tickers):  # senza duplicati, ordine preservato
            try:
                tk = yf.Ticker(t)
                storia = cambio_yahoo(t, tk.history(period="2mo", auto_adjust=False))
                chiusure = storia["Close"].dropna()
                if chiusure.empty:
                    risultato[t] = Quotazione(ticker=t, errore="nessun dato")
                    continue
                ultimo = float(chiusure.iloc[-1])
                def indietro(n: int) -> float | None:
                    return float(chiusure.iloc[-1 - n]) if len(chiusure) > n else None
                risultato[t] = Quotazione(
                    ticker=t,
                    prezzo=round(ultimo, 4),
                    data=chiusure.index[-1].date().isoformat(),
                    var_1g_pct=_pct(ultimo, indietro(1)),
                    var_5g_pct=_pct(ultimo, indietro(5)),
                    var_1m_pct=_pct(ultimo, indietro(21)),
                    valuta=_valuta(tk),
                )
            except Exception as e:  # la fonte gratuita a volte fallisce: non blocchiamo il brief
                log.warning("Quotazione non disponibile per %s: %s", t, e)
                risultato[t] = Quotazione(ticker=t, errore=str(e)[:200])
        return risultato

    def scheda(self, ticker: str) -> Scheda:
        import yfinance as yf

        q = self.quotazioni([ticker])[ticker]
        scheda = Scheda(ticker=ticker, quotazione=q)
        tk = yf.Ticker(ticker)
        try:
            info = tk.info or {}
            scheda.profilo = {k: info[k] for k in CAMPI_PROFILO if info.get(k) is not None}
        except Exception as e:
            scheda.errore = f"profilo non disponibile: {e}"[:200]
        try:
            notizie = []
            for n in (tk.news or [])[:10]:
                c = n.get("content", n)
                titolo = c.get("title")
                if not titolo:
                    continue
                url = (c.get("canonicalUrl") or {}).get("url") or c.get("link") or ""
                notizie.append({"titolo": titolo, "data": str(c.get("pubDate", ""))[:10], "url": url})
            scheda.notizie = notizie
        except Exception as e:
            log.warning("Notizie non disponibili per %s: %s", ticker, e)
        try:
            cal = tk.calendar
            date_utili = cal.get("Earnings Date") if isinstance(cal, dict) else None
            if date_utili:
                prima = date_utili[0]
                scheda.prossima_trimestrale = prima.isoformat() if isinstance(prima, date) else str(prima)
        except Exception:
            pass
        return scheda


def fonte_predefinita() -> FonteDati:
    """Chiusure USA da Nasdaq, il resto e le riserve da Yahoo (provata dal vivo il 12/12/2026).

    Con `DESK_FONTE=pubblica` legge le chiusure del mattino dal repo pubblico dei calcoli (serve quando Yahoo
    non è raggiungibile, per esempio dal container di Claude).
    """
    import os

    if os.environ.get("DESK_FONTE", "").strip().lower() == "pubblica":
        from .mercato_pubblico import FontePubblica

        return FontePubblica()
    from .fonti import NasdaqConFallback  # import locale: desk.fonti importa da questo modulo

    return NasdaqConFallback()
