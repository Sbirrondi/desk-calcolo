"""Sensori «trimestrali e stime» e «flussi degli ETF». Fonti gratuite (Yahoo via yfinance), senza chiavi.

**Trimestrali** (book e tesi prima, poi la watchlist):
- revisioni delle stime di utile per azione: trimestre e anno in corso, oggi contro 30 giorni fa, e quanti analisti
  hanno alzato o tagliato negli ultimi 30 giorni;
- ultima sorpresa (utile riportato contro atteso);
- reazione storica ai conti: movimento medio assoluto del titolo nel giorno dei conti (ultimi 8 trimestri), da
  confrontare col movimento atteso dalle opzioni (`dati/alternativi/`) quando i conti sono entro 10 giorni.

**Flussi degli ETF** (settori, temi, obbligazioni, crypto): nessuna fonte gratuita dà i flussi veri, quindi si stimano
dalla variazione delle quote in circolazione per il prezzo (creazioni e rimborsi), archiviando il dato ogni giorno;
nei primi giorni c'è solo la **rotazione**: rendimento a 20 sedute di ogni ETF contro SPY.

Regole pure; la rete è nelle funzioni `scarica_*`. Una fonte che cade non ferma le altre.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

from .alternativi import universo
from .config import Config

ETF: dict[str, str] = {
    "XLK": "Tecnologia", "SMH": "Semiconduttori", "XLF": "Finanziari", "XLE": "Energia", "XLV": "Salute",
    "XLI": "Industriali", "XLU": "Utility", "XLY": "Consumi discrezionali", "XLP": "Consumi di base",
    "XLB": "Materiali", "XLRE": "Immobiliare", "XLC": "Comunicazioni", "ITA": "Difesa", "URA": "Uranio",
    "XBI": "Biotech", "IWM": "Small cap USA", "EFA": "Azioni sviluppate ex USA", "EEM": "Emergenti",
    "TLT": "Treasury lunghi", "HYG": "High yield", "LQD": "Investment grade", "GLD": "Oro",
    "IBIT": "Bitcoin spot", "ETHA": "Ether spot",
}

PREDEFINITI: dict[str, Any] = {
    "max_titoli": 30,
    "soglia_revisione_pct": 5.0,
    "min_analisti_revisione": 3,
    "giorni_conti_vicini": 10,
    "trimestri_reazione": 8,
    "rapporto_opzioni_care": 1.3,
    "rapporto_opzioni_economiche": 0.75,
    "soglia_rotazione_pct": 5.0,
    "soglia_flusso_pct": 3.0,
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("trimestrali") or {})}


def _f(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


# ---------------------------------------------------------------- stime e revisioni

def revisioni(trend: dict[str, dict], conteggi: dict[str, dict]) -> dict:
    """`trend`: periodo ('0q', '0y'...) -> {'current', '30daysAgo'}; `conteggi`: periodo -> {'upLast30days', 'downLast30days'}."""
    uscita = {}
    for periodo in ("0q", "0y"):
        t = trend.get(periodo) or {}
        ora, prima = _f(t.get("current")), _f(t.get("30daysAgo"))
        c = conteggi.get(periodo) or {}
        su, giu = int(_f(c.get("upLast30days")) or 0), int(_f(c.get("downLast30days")) or 0)
        var = round(100 * (ora / prima - 1), 1) if ora is not None and prima not in (None, 0) and prima > 0 else None
        uscita[periodo] = {"stima": ora, "stima_30g": prima, "var_30g_pct": var, "alzate": su, "tagliate": giu}
    return uscita


def reazione_storica(date_conti: Iterable[datetime], chiusure: dict[date, float], massimo: int) -> dict:
    """Movimento assoluto medio sui conti: chiusura del primo giorno con i conti noti contro quella precedente.

    Conti prima dell'apertura: il giorno stesso; dopo la chiusura (ora ≥ 16 a New York): il giorno dopo.
    """
    giorni = sorted(chiusure)
    mosse = []
    for quando in sorted(date_conti, reverse=True):
        d = quando.date()
        if quando.hour >= 16:
            d += timedelta(days=1)
        dopo = [g for g in giorni if g >= d]
        prima = [g for g in giorni if g < d]
        if not dopo or not prima or dopo[0] > d + timedelta(days=4):
            continue
        mosse.append(100 * (chiusure[dopo[0]] / chiusure[prima[-1]] - 1))
        if len(mosse) >= massimo:
            break
    if not mosse:
        return {"n": 0, "medio_assoluto_pct": None, "ultime": []}
    return {"n": len(mosse), "medio_assoluto_pct": round(sum(abs(m) for m in mosse) / len(mosse), 1),
            "ultime": [round(m, 1) for m in mosse[:4]]}


def segnali_trimestrali(schede: Iterable[dict], oggi: date, attesi: dict[str, float], p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    out = []
    for s in schede:
        t = s["ticker"]
        r = (s.get("revisioni") or {}).get("0y") or {}
        var, su, giu = r.get("var_30g_pct"), r.get("alzate", 0), r.get("tagliate", 0)
        if var is not None and abs(var) >= p["soglia_revisione_pct"] and \
                (su if var > 0 else giu) >= p["min_analisti_revisione"] and (su > giu if var > 0 else giu > su):
            verso = "su" if var > 0 else "giu"
            out.append({"ticker": t, "tipo": f"revisioni_stime_{verso}", "forza": "media",
                        "messaggio": f"{t}: stima di utile dell'anno {var:+.1f}% in 30 giorni "
                                     f"({su} analisti l'hanno alzata, {giu} tagliata)"})
        prossimi = s.get("prossimi_conti")
        reaz = (s.get("reazione") or {}).get("medio_assoluto_pct")
        if prossimi and (date.fromisoformat(prossimi) - oggi).days <= p["giorni_conti_vicini"]:
            atteso = attesi.get(t)
            testo = f"{t}: conti il {prossimi}"
            if reaz is not None:
                testo += f"; storicamente si muove in media del {reaz:.1f}% sui conti"
            if reaz and atteso:
                rapporto = atteso / reaz
                testo += f", le opzioni prezzano ±{atteso:.1f}%"
                if rapporto >= p["rapporto_opzioni_care"]:
                    testo += " (opzioni care rispetto alla storia)"
                elif rapporto <= p["rapporto_opzioni_economiche"]:
                    testo += " (opzioni economiche rispetto alla storia)"
            if s.get("ultima_sorpresa_pct") is not None:
                testo += f"; ultima sorpresa {s['ultima_sorpresa_pct']:+.1f}%"
            out.append({"ticker": t, "tipo": "conti_vicini", "forza": "media", "messaggio": testo})
    return out


# ---------------------------------------------------------------- ETF

def rotazione(chiusure: dict[str, dict[date, float]], sedute: int = 20) -> dict[str, float]:
    """Rendimento a `sedute` sedute di ogni ETF meno quello di SPY, in punti percentuali."""
    def rend(serie):
        giorni = sorted(serie)
        if len(giorni) <= sedute:
            return None
        return 100 * (serie[giorni[-1]] / serie[giorni[-1 - sedute]] - 1)
    spy = rend(chiusure.get("SPY") or {})
    if spy is None:
        return {}
    return {t: round(r - spy, 1) for t, s in chiusure.items() if t != "SPY" and (r := rend(s)) is not None}


def flussi(oggi_quote: dict[str, dict], precedenti: dict[str, dict]) -> dict[str, dict]:
    """Flusso stimato = variazione delle quote in circolazione × prezzo di oggi; in % del patrimonio di prima."""
    uscita = {}
    for t, x in oggi_quote.items():
        prima = precedenti.get(t)
        q, q0, prezzo = _f(x.get("quote")), _f((prima or {}).get("quote")), _f(x.get("prezzo"))
        if not (q and q0 and prezzo):
            continue
        dollari = (q - q0) * prezzo
        uscita[t] = {"dal": prima.get("data"), "flusso_usd": round(dollari), "flusso_pct": round(100 * (q / q0 - 1), 2)}
    return uscita


def segnali_etf(rot: dict[str, float], fl: dict[str, dict], p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    out = []
    for t, v in sorted(rot.items(), key=lambda x: -abs(x[1])):
        if abs(v) >= p["soglia_rotazione_pct"]:
            out.append({"ticker": t, "tipo": "rotazione_forte" if v > 0 else "rotazione_debole", "forza": "bassa",
                        "messaggio": f"{t} ({ETF.get(t, t)}): {v:+.1f} punti contro SPY in 20 sedute"})
    for t, f in fl.items():
        if abs(f["flusso_pct"]) >= p["soglia_flusso_pct"]:
            out.append({"ticker": t, "tipo": "etf_afflussi" if f["flusso_pct"] > 0 else "etf_deflussi",
                        "forza": "media",
                        "messaggio": f"{t} ({ETF.get(t, t)}): quote in circolazione {f['flusso_pct']:+.1f}% dal "
                                     f"{f['dal']} (circa {f['flusso_usd'] / 1e6:+,.0f} mln $ stimati)"})
    return out


# ---------------------------------------------------------------- rete

def _tabella_dict(df) -> dict[str, dict]:
    if df is None or getattr(df, "empty", True):
        return {}
    return {str(i): {str(k): v for k, v in riga.items()} for i, riga in df.iterrows()}


def scarica_schede(tickers: list[str], oggi: date, p: dict) -> list[dict]:
    import yfinance as yf

    schede = []
    for t in tickers[: p["max_titoli"]]:
        s: dict[str, Any] = {"ticker": t}
        try:
            tk = yf.Ticker(t)
            s["revisioni"] = revisioni(_tabella_dict(tk.eps_trend), _tabella_dict(tk.eps_revisions))
            ed = tk.get_earnings_dates(limit=12)
            passati, futuri = [], []
            if ed is not None and not ed.empty:
                for quando, riga in ed.iterrows():
                    q = quando.to_pydatetime()
                    (futuri if q.date() >= oggi else passati).append((q, riga))
            if futuri:
                s["prossimi_conti"] = min(futuri, key=lambda x: x[0])[0].date().isoformat()
            if passati:
                ultimo = max(passati, key=lambda x: x[0])[1]
                s["ultima_sorpresa_pct"] = _f(ultimo.get("Surprise(%)"))
                storia = tk.history(period="3y", auto_adjust=True)
                chiusure = {i.date(): float(v) for i, v in storia["Close"].dropna().items()}
                s["reazione"] = reazione_storica([q for q, _ in passati], chiusure, p["trimestri_reazione"])
        except Exception as e:  # noqa: BLE001
            s["errore"] = f"{type(e).__name__}: {e}"[:200]
        schede.append(s)
    return schede


def scarica_etf() -> tuple[dict[str, dict[date, float]], dict[str, dict]]:
    import yfinance as yf

    simboli = list(ETF) + ["SPY"]
    tabella = yf.download(simboli, period="3mo", auto_adjust=True, progress=False, group_by="ticker", threads=True)
    chiusure, quote = {}, {}
    for t in simboli:
        try:
            chiusure[t] = {i.date(): float(v) for i, v in tabella[t]["Close"].dropna().items()}
        except (KeyError, TypeError):
            continue
    for t in ETF:
        try:
            info = yf.Ticker(t).info
            quote[t] = {"quote": info.get("sharesOutstanding"), "prezzo": info.get("navPrice") or info.get("previousClose")}
        except Exception:  # noqa: BLE001
            continue
    return chiusure, quote


# ---------------------------------------------------------------- insieme

def _attesi_dalle_opzioni(cartella) -> dict[str, float]:
    file = sorted(cartella.glob("????-??-??.json")) if cartella.is_dir() else []
    try:
        opz = json.loads(file[-1].read_text(encoding="utf-8")).get("opzioni", []) if file else []
    except (ValueError, OSError):
        return {}
    return {a["ticker"]: a["movimento_atteso_pct"] for a in opz if a.get("movimento_atteso_pct")}


def _quote_precedenti(cartella, oggi: date) -> dict[str, dict]:
    file = [f for f in sorted(cartella.glob("????-??-??.json")) if f.stem < oggi.isoformat()] if cartella.is_dir() else []
    try:
        vecchio = json.loads(file[-1].read_text(encoding="utf-8")) if file else {}
    except (ValueError, OSError):
        return {}
    return {t: {**x, "data": vecchio.get("data")} for t, x in (vecchio.get("quote_etf") or {}).items()}


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    u = universo(config)
    cartella = config.cartella_dati / "trimestrali"
    esito: dict[str, Any] = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "schede": [], "rotazione": {}, "quote_etf": {}, "flussi": {}, "segnali": [], "errori": {}}
    try:
        esito["schede"] = scarica_schede(u["usa"], oggi, p)
        esito["segnali"] += segnali_trimestrali([s for s in esito["schede"] if "errore" not in s], oggi,
                                                _attesi_dalle_opzioni(config.cartella_dati / "alternativi"), p)
    except Exception as e:  # noqa: BLE001
        esito["errori"]["trimestrali"] = f"{type(e).__name__}: {e}"[:300]
    try:
        chiusure, quote = scarica_etf()
        esito["rotazione"] = rotazione(chiusure)
        esito["quote_etf"] = quote
        esito["flussi"] = flussi(quote, _quote_precedenti(cartella, oggi))
        esito["segnali"] += segnali_etf(esito["rotazione"], esito["flussi"], p)
    except Exception as e:  # noqa: BLE001
        esito["errori"]["etf"] = f"{type(e).__name__}: {e}"[:300]
    for s in esito["segnali"]:
        s["nel_book"] = s.get("ticker") in u["book"]
        s["con_tesi"] = s.get("ticker") in u["tesi"]
    esito["segnali"].sort(key=lambda s: (not s["nel_book"], not s["con_tesi"]))
    if scrivi:
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1, default=str),
                                                          encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def in_markdown(e: dict) -> str:
    r = [f"# Trimestrali, stime e flussi degli ETF del {e['data']}", "",
         "Fonte: Yahoo Finance (stime di consenso, date dei conti, prezzi, quote degli ETF). I flussi sono stimati "
         "dalle quote in circolazione.", "", "## Segnali"]
    if not e["segnali"]:
        r.append("- Nessun segnale oltre le soglie.")
    for s in e["segnali"]:
        dove = " **[book]**" if s.get("nel_book") else (" [tesi]" if s.get("con_tesi") else "")
        r.append(f"- {s['messaggio']}{dove}")
    righe = [s for s in e["schede"] if (s.get("revisioni") or {}).get("0y", {}).get("var_30g_pct") is not None]
    if righe:
        r += ["", "## Stime di utile dell'anno: revisioni a 30 giorni", "",
              "| Titolo | Stima | 30 giorni fa | Var. | Alzate | Tagliate | Prossimi conti | Reazione media |",
              "|---|---:|---:|---:|---:|---:|---|---:|"]
        for s in righe:
            x = s["revisioni"]["0y"]
            reaz = (s.get("reazione") or {}).get("medio_assoluto_pct")
            r.append(f"| {s['ticker']} | {x['stima']:.2f} | {x['stima_30g']:.2f} | {x['var_30g_pct']:+.1f}% | "
                     f"{x['alzate']} | {x['tagliate']} | {s.get('prossimi_conti', '–')} | "
                     f"{f'±{reaz:.1f}%' if reaz is not None else '–'} |")
    if e["rotazione"]:
        r += ["", "## Rotazione: 20 sedute contro SPY (punti percentuali)"]
        ordinati = sorted(e["rotazione"].items(), key=lambda x: -x[1])
        r.append("- Più forti: " + ", ".join(f"{t} {v:+.1f}" for t, v in ordinati[:5]))
        r.append("- Più deboli: " + ", ".join(f"{t} {v:+.1f}" for t, v in ordinati[-5:]))
    if e["flussi"]:
        r += ["", "## Flussi stimati degli ETF"]
        for t, f in sorted(e["flussi"].items(), key=lambda x: -abs(x[1]["flusso_usd"]))[:8]:
            r.append(f"- {t} ({ETF.get(t, t)}): {f['flusso_usd'] / 1e6:+,.0f} mln $ ({f['flusso_pct']:+.2f}% delle quote) "
                     f"dal {f['dal']}")
    else:
        r += ["", "## Flussi stimati degli ETF", "- Servono almeno due giorni di quote archiviate."]
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
