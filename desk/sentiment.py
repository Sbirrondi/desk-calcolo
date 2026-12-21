"""Sensori di notizie, sentiment online e calendario della settimana. Fonti gratuite, senza chiavi.

- **notizie**: Yahoo Finance (yfinance) e Google News RSS per ticker; tono dei titoli con un piccolo lessico
  finanziario (grezzo: serve a vedere un cambio, non a giudicare una notizia).
- **reddit**: menzioni su Reddit aggregate da ApeWisdom (wallstreetbets, stocks, investing...), con il confronto a 24 ore.
- **stocktwits**: messaggi pubblici con etichetta rialzista o ribassista, solo book e tesi.
- **calendario**: date delle trimestrali da Yahoo per book, tesi e watchlist; dati macro USA ed euro della settimana
  (calendario pubblico di Forex Factory) con impatto alto o medio.

Google Trends non c'è: non ha un'interfaccia gratuita ufficiale e quella non ufficiale viene bloccata dai server di
GitHub. Le regole sono funzioni pure; la rete è solo nelle funzioni `scarica_*`. Una fonte che cade non ferma le altre.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Iterable
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

from .alternativi import UA_PREDEFINITO, universo
from .config import Config

GOOGLE_NEWS = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
APEWISDOM = "https://apewisdom.io/api/v1.0/filter/all-stocks/page/{pagina}"
STOCKTWITS = "https://api.stocktwits.com/api/2/streams/symbol/{ticker}.json"
FOREXFACTORY = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

PREDEFINITI: dict[str, Any] = {
    "max_titoli_notizie": 25,
    "ore_notizie": 36,
    "soglia_tono": 0.5,
    "min_titoli_tono": 4,
    "moltiplicatore_notizie": 3.0,
    "min_notizie_picco": 6,
    "pagine_apewisdom": 3,
    "min_menzioni": 20,
    "moltiplicatore_menzioni": 3.0,
    "max_titoli_stocktwits": 15,
    "min_etichettati_stocktwits": 10,
    "stocktwits_alto": 0.85,
    "stocktwits_basso": 0.35,
    "giorni_calendario": 8,
    "valute_macro": ["USD", "EUR"],
    "impatto_macro": ["High", "Medium"],
}

NOTE_EVENTI = {
    "Main Refinancing Rate": " — tasso di rifinanziamento BCE: quello sui depositi, citato dai giornali, è 0,15 punti più basso",
}

POSITIVE = set("""beat beats raise raises raised upgrade upgrades upgraded record surge surges soar soars jump jumps
rally rallies gain gains strong growth profit profitable wins win award awarded contract buyback outperform bullish
expands expansion approval approved partnership breakthrough tops exceed exceeds exceeded boost boosts""".split())
NEGATIVE = set("""miss misses missed cut cuts lower lowers lowered downgrade downgrades downgraded plunge plunges fall
falls drop drops slump slumps loss losses weak lawsuit probe investigation recall delay delayed warning warns bearish
default bankruptcy layoffs fraud short sell-off selloff decline declines tumble tumbles halt halted dilution offering""".split())


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("sentiment") or {})}


def _http(url: str, limite: int = 5_000_000, accetta: str = "application/json") -> bytes:
    richiesta = Request(url, headers={"User-Agent": UA_PREDEFINITO, "Accept": accetta})
    with urlopen(richiesta, timeout=20) as r:
        dati = r.read(limite + 1)
    if len(dati) > limite:
        raise ValueError("risposta troppo grande")
    return dati


# ---------------------------------------------------------------- notizie

def tono(titolo: str) -> int:
    """+1, 0 o -1 contando parole positive e negative del lessico."""
    parole = re.findall(r"[a-z\-]+", titolo.lower())
    s = sum(p in POSITIVE for p in parole) - sum(p in NEGATIVE for p in parole)
    return (s > 0) - (s < 0)


def leggi_rss(xml: bytes | str) -> list[dict]:
    radice = ET.fromstring(xml)
    righe = []
    for it in radice.iter("item"):
        quando = None
        try:
            quando = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError):
            pass
        righe.append({"titolo": (it.findtext("title") or "").strip(), "url": it.findtext("link") or "",
                      "fonte": it.findtext("source") or "", "quando": quando.isoformat() if quando else None})
    return righe


def leggi_yahoo(news: list[dict]) -> list[dict]:
    """Accetta sia il formato vecchio di yfinance (title, link, providerPublishTime) sia quello nuovo (content)."""
    righe = []
    for n in news or []:
        c = n.get("content") or n
        quando = c.get("pubDate") or c.get("providerPublishTime")
        if isinstance(quando, (int, float)):
            quando = datetime.fromtimestamp(quando, timezone.utc).isoformat()
        url = (c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else c.get("link")
        fonte = (c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else c.get("publisher")
        if c.get("title"):
            righe.append({"titolo": c["title"].strip(), "url": url or "", "fonte": fonte or "", "quando": quando})
    return righe


PAROLE_VUOTE = {"the", "inc", "corp", "corporation", "holdings", "group", "company", "co", "ltd", "plc", "sa", "nv",
                "class", "etf", "trust", "fund", "technologies", "technology", "systems", "international"}


def chiavi_nome(ticker: str, nome: str = "") -> set[str]:
    """Le parole che rendono un titolo pertinente: il ticker e la prima parola significativa del nome."""
    chiavi = {ticker.lower()}
    for parola in re.findall(r"[a-z0-9]+", (nome or "").lower()):
        if len(parola) >= 3 and parola not in PAROLE_VUOTE:
            chiavi.add(parola)
            break
    return chiavi


def pertinente(titolo: str, chiavi: set[str]) -> bool:
    parole = set(re.findall(r"[a-z0-9]+", titolo.lower()))
    return bool(parole & chiavi)


def riassumi_notizie(ticker: str, righe: list[dict], adesso: datetime, p: dict | None = None,
                     ieri: int | None = None, nome: str = "") -> dict:
    """Il tono conta solo i titoli che nominano il titolo o la società (i feed portano anche notizie di contorno)."""
    p = {**PREDEFINITI, **(p or {})}
    chiavi = chiavi_nome(ticker, nome) if nome else None
    limite = adesso - timedelta(hours=p["ore_notizie"])
    visti, recenti = set(), []
    for r in righe:
        chiave = re.sub(r"\W+", " ", r["titolo"].lower()).strip()[:80]
        if chiave in visti:
            continue
        visti.add(chiave)
        try:
            quando = datetime.fromisoformat(str(r["quando"]).replace("Z", "+00:00")) if r.get("quando") else None
        except ValueError:
            quando = None
        if quando is None or quando >= limite:
            recenti.append({**r, "tono": tono(r["titolo"]) if chiavi is None or pertinente(r["titolo"], chiavi) else 0})
    toni = [r["tono"] for r in recenti if r["tono"]]
    media = round(sum(toni) / len(toni), 2) if toni else 0.0
    return {"ticker": ticker, "n": len(recenti), "n_ieri": ieri, "tono": media, "con_tono": len(toni),
            "titoli": recenti[:5]}


def segnali_notizie(riassunti: Iterable[dict], p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    segnali = []
    for a in riassunti:
        t = a["ticker"]
        if a["con_tono"] >= p["min_titoli_tono"] and abs(a["tono"]) >= p["soglia_tono"]:
            verso = "positivo" if a["tono"] > 0 else "negativo"
            esempio = next((x for x in a["titoli"] if x["tono"] == (1 if a["tono"] > 0 else -1)), a["titoli"][0])
            segnali.append({"ticker": t, "tipo": f"notizie_tono_{verso}", "forza": "media", "url": esempio["url"],
                            "messaggio": f"{t}: tono delle notizie {verso} ({a['con_tono']} titoli con tono, "
                                         f"media {a['tono']:+.2f}), es. «{esempio['titolo'][:90]}»"})
        if a.get("n_ieri") is not None and a["n"] >= p["min_notizie_picco"] \
                and a["n"] >= p["moltiplicatore_notizie"] * max(a["n_ieri"], 1):
            segnali.append({"ticker": t, "tipo": "notizie_picco", "forza": "media",
                            "messaggio": f"{t}: {a['n']} notizie nelle ultime {p['ore_notizie']} ore contro "
                                         f"{a['n_ieri']} ieri"})
    return segnali


# ---------------------------------------------------------------- Reddit (ApeWisdom) e StockTwits

def segnali_reddit(righe: list[dict], tickers: Iterable[str], p: dict | None = None) -> tuple[list[dict], list[dict]]:
    """(menzioni dei nostri titoli, segnali). Segnale se le menzioni si moltiplicano in 24 ore."""
    p = {**PREDEFINITI, **(p or {})}
    nostri = set(tickers)
    trovati, segnali = [], []
    for r in righe:
        t = str(r.get("ticker", "")).upper()
        if t not in nostri:
            continue
        ora, prima = int(r.get("mentions") or 0), int(r.get("mentions_24h_ago") or 0)
        trovati.append({"ticker": t, "menzioni": ora, "menzioni_ieri": prima, "rango": r.get("rank"),
                        "rango_ieri": r.get("rank_24h_ago")})
        if ora >= p["min_menzioni"] and ora >= p["moltiplicatore_menzioni"] * max(prima, 1):
            segnali.append({"ticker": t, "tipo": "reddit_menzioni_in_crescita", "forza": "media",
                            "messaggio": f"{t}: {ora} menzioni su Reddit in 24 ore contro {prima} il giorno prima "
                                         f"(rango {r.get('rank')})"})
    return trovati, segnali


def riassumi_stocktwits(ticker: str, dati: dict) -> dict:
    tori = orsi = 0
    for m in dati.get("messages") or []:
        etichetta = ((m.get("entities") or {}).get("sentiment") or {}).get("basic")
        tori += etichetta == "Bullish"
        orsi += etichetta == "Bearish"
    totale = tori + orsi
    return {"ticker": ticker, "messaggi": len(dati.get("messages") or []), "rialzisti": tori, "ribassisti": orsi,
            "quota_rialzista": round(tori / totale, 2) if totale else None}


def segnali_stocktwits(riassunti: Iterable[dict], p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    segnali = []
    for a in riassunti:
        q = a.get("quota_rialzista")
        if q is None or a["rialzisti"] + a["ribassisti"] < p["min_etichettati_stocktwits"]:
            continue
        if q >= p["stocktwits_alto"] or q <= p["stocktwits_basso"]:
            tipo = "stocktwits_euforia" if q >= p["stocktwits_alto"] else "stocktwits_pessimismo"
            segnali.append({"ticker": a["ticker"], "tipo": tipo, "forza": "bassa", "quota_rialzista": q,
                            "messaggio": f"{a['ticker']}: su StockTwits {round(100 * q)}% dei messaggi etichettati "
                                         f"è rialzista ({a['rialzisti'] + a['ribassisti']} etichettati)"})
    return segnali


# ---------------------------------------------------------------- calendario

def leggi_macro(eventi: list[dict], oggi: date, p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    righe = []
    for e in eventi or []:
        if e.get("country") not in p["valute_macro"] or e.get("impact") not in p["impatto_macro"]:
            continue
        try:
            quando = datetime.fromisoformat(e["date"])
        except (KeyError, ValueError):
            continue
        if quando.date() < oggi:
            continue
        righe.append({"quando": quando.isoformat(), "giorno": quando.date().isoformat(), "valuta": e["country"],
                      "evento": e.get("title", ""), "impatto": "alto" if e["impact"] == "High" else "medio",
                      "previsione": e.get("forecast") or "", "precedente": e.get("previous") or ""})
    return sorted(righe, key=lambda r: r["quando"])


def date_trimestrali(calendari: dict[str, Any], oggi: date, giorni: int) -> list[dict]:
    """Dalle risposte di yfinance `Ticker.calendar` (dict con 'Earnings Date'), le trimestrali entro `giorni`."""
    fine = oggi + timedelta(days=giorni)
    righe = []
    for t, cal in calendari.items():
        if not isinstance(cal, dict):
            continue
        date_ = cal.get("Earnings Date") or []
        if not isinstance(date_, (list, tuple)):
            date_ = [date_]
        for d in date_:
            d = d if isinstance(d, date) else _data(d)
            if d and oggi <= d <= fine:
                righe.append({"ticker": t, "giorno": d.isoformat(),
                              "stima_eps": cal.get("Earnings Average"), "stima_ricavi": cal.get("Revenue Average")})
                break
    return sorted(righe, key=lambda r: (r["giorno"], r["ticker"]))


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---------------------------------------------------------------- rete

def scarica_notizie(tickers: list[str], nomi: dict[str, str], p: dict) -> dict[str, list[dict]]:
    import yfinance as yf

    uscita = {}
    for t in tickers[: p["max_titoli_notizie"]]:
        righe = []
        try:
            righe += leggi_yahoo(yf.Ticker(t).news)
        except Exception:  # noqa: BLE001
            pass
        try:
            q = quote_plus(f'"{nomi.get(t) or t}" stock')
            righe += leggi_rss(_http(GOOGLE_NEWS.format(q=q), accetta="application/rss+xml"))
        except Exception:  # noqa: BLE001
            pass
        uscita[t] = righe
    return uscita


def scarica_reddit(p: dict, http: Callable[[str], bytes] = _http) -> list[dict]:
    righe = []
    for pagina in range(1, p["pagine_apewisdom"] + 1):
        righe += json.loads(http(APEWISDOM.format(pagina=pagina))).get("results", [])
    return righe


def scarica_stocktwits(tickers: list[str], p: dict, http: Callable[[str], bytes] = _http) -> list[dict]:
    return [riassumi_stocktwits(t, json.loads(http(STOCKTWITS.format(ticker=t))))
            for t in tickers[: p["max_titoli_stocktwits"]]]


def scarica_trimestrali(tickers: list[str]) -> dict[str, Any]:
    import yfinance as yf

    uscita = {}
    for t in tickers:
        try:
            uscita[t] = yf.Ticker(t).calendar
        except Exception:  # noqa: BLE001
            continue
    return uscita


# ---------------------------------------------------------------- insieme

def _ieri(cartella, oggi: date) -> dict[str, int]:
    file = sorted(f for f in cartella.glob("*.json") if f.stem < oggi.isoformat()) if cartella.is_dir() else []
    try:
        return {a["ticker"]: a["n"] for a in json.loads(file[-1].read_text(encoding="utf-8")).get("notizie", [])} \
            if file else {}
    except (ValueError, KeyError, TypeError):
        return {}


def raccogli(config: Config, oggi: date | None = None, sensori: Iterable[str] = ("notizie", "reddit", "stocktwits"),
             scrivi: bool = True) -> dict:
    oggi = oggi or date.today()
    adesso = datetime.now(timezone.utc)
    p = parametri(config)
    u = universo(config)
    nomi = {w["ticker"]: w.get("nome", "") for w in config.watchlist}
    cartella = config.cartella_dati / "sentiment"
    esito: dict[str, Any] = {"data": oggi.isoformat(), "creato": adesso.strftime("%Y-%m-%dT%H:%MZ"),
                             "notizie": [], "reddit": [], "stocktwits": [], "segnali": [], "errori": {}}
    sensori = set(sensori)
    prioritari = list(dict.fromkeys(u["book"] + u["tesi"]))
    if "notizie" in sensori:
        try:
            ieri = _ieri(cartella, oggi)
            grezze = scarica_notizie(list(dict.fromkeys(prioritari + u["tutti"])), nomi, p)
            esito["notizie"] = [riassumi_notizie(t, r, adesso, p, ieri.get(t), nomi.get(t, ""))
                                 for t, r in grezze.items()]
            esito["segnali"] += segnali_notizie(esito["notizie"], p)
        except Exception as e:  # noqa: BLE001
            esito["errori"]["notizie"] = f"{type(e).__name__}: {e}"[:300]
    if "reddit" in sensori:
        try:
            esito["reddit"], segnali = segnali_reddit(scarica_reddit(p), u["usa"], p)
            esito["segnali"] += segnali
        except Exception as e:  # noqa: BLE001
            esito["errori"]["reddit"] = f"{type(e).__name__}: {e}"[:300]
    if "stocktwits" in sensori:
        try:
            esito["stocktwits"] = scarica_stocktwits([t for t in prioritari if t in u["usa"]], p)
            esito["segnali"] += segnali_stocktwits(esito["stocktwits"], p)
        except Exception as e:  # noqa: BLE001
            esito["errori"]["stocktwits"] = f"{type(e).__name__}: {e}"[:300]
    for s in esito["segnali"]:
        s["nel_book"] = s.get("ticker") in u["book"]
        s["con_tesi"] = s.get("ticker") in u["tesi"]
    esito["segnali"].sort(key=lambda s: (not s["nel_book"], not s["con_tesi"]))
    if scrivi:
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1,
                                                                      default=str), encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def calendario(config: Config, oggi: date | None = None, scrivi: bool = True,
               http: Callable[[str], bytes] = _http) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    u = universo(config)
    esito: dict[str, Any] = {"data": oggi.isoformat(), "trimestrali": [], "macro": [], "errori": {}}
    try:
        esito["trimestrali"] = date_trimestrali(scarica_trimestrali(u["tutti"]), oggi, p["giorni_calendario"])
        for r in esito["trimestrali"]:
            r["nel_book"], r["con_tesi"] = r["ticker"] in u["book"], r["ticker"] in u["tesi"]
    except Exception as e:  # noqa: BLE001
        esito["errori"]["trimestrali"] = f"{type(e).__name__}: {e}"[:300]
    try:
        esito["macro"] = leggi_macro(json.loads(http(FOREXFACTORY)), oggi, p)
    except Exception as e:  # noqa: BLE001
        esito["errori"]["macro"] = f"{type(e).__name__}: {e}"[:300]
    if scrivi:
        cartella = config.cartella_dati / "calendario"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1,
                                                                      default=str), encoding="utf-8")
        (cartella / "ultimo.md").write_text(calendario_md(esito), encoding="utf-8")
    return esito


# ---------------------------------------------------------------- markdown

def in_markdown(e: dict) -> str:
    r = [f"# Notizie e sentiment del {e['data']}", "",
         "Fonti gratuite: Yahoo Finance e Google News (titoli), ApeWisdom (menzioni Reddit), StockTwits. Il tono è "
         "un conteggio grezzo di parole: guardalo come cambio, non come giudizio.", "", "## Segnali"]
    if not e["segnali"]:
        r.append("- Nessun segnale oltre le soglie.")
    for s in e["segnali"]:
        dove = " **[book]**" if s.get("nel_book") else (" [tesi]" if s.get("con_tesi") else "")
        link = f" ([fonte]({s['url']}))" if s.get("url") else ""
        r.append(f"- {s['messaggio']}{dove}{link}")
    if e["reddit"]:
        r += ["", "## Menzioni su Reddit (24 ore)"]
        for x in sorted(e["reddit"], key=lambda x: -x["menzioni"])[:10]:
            r.append(f"- {x['ticker']}: {x['menzioni']} (ieri {x['menzioni_ieri']}, rango {x['rango']})")
    tw = [x for x in e["stocktwits"] if x.get("quota_rialzista") is not None]
    if tw:
        r += ["", "## StockTwits: quota di messaggi rialzisti (book e tesi)"]
        r += [f"- {x['ticker']}: {round(100 * x['quota_rialzista'])}% su {x['rialzisti'] + x['ribassisti']}" for x in tw]
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"


def calendario_md(e: dict) -> str:
    r = [f"# Calendario della settimana (dal {e['data']})", "", "## Trimestrali (book, tesi, watchlist)"]
    if not e["trimestrali"]:
        r.append("- Nessuna trimestrale nei prossimi giorni.")
    for x in e["trimestrali"]:
        dove = " **[book]**" if x.get("nel_book") else (" [tesi]" if x.get("con_tesi") else "")
        stima = f", EPS atteso {x['stima_eps']}" if x.get("stima_eps") is not None else ""
        r.append(f"- {x['giorno']}: {x['ticker']}{dove}{stima}")
    r += ["", "## Dati macro (USD ed EUR, impatto alto e medio; ora di New York)"]
    if not e["macro"]:
        r.append("- Nessun dato disponibile.")
    for x in e["macro"]:
        dettagli = ", ".join(v for v in (f"previsto {x['previsione']}" if x["previsione"] else "",
                                         f"precedente {x['precedente']}" if x["precedente"] else "") if v)
        nota = NOTE_EVENTI.get(x["evento"], "")
        r.append(f"- {x['quando'][:16].replace('T', ' ')} {x['valuta']} {x['evento']} ({x['impatto']}"
                 f"{'; ' + dettagli if dettagli else ''}){nota}")
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
