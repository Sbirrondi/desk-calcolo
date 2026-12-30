"""Sensori alternativi: insider (SEC Form 4), opzioni (Yahoo) e quote Polymarket.

Fonti gratuite e senza chiave, lette dal motore su GitHub Actions dopo `desk dati`:
- **insider**: EDGAR della SEC (submissions JSON e XML dei Form 4). Solo titoli USA.
- **opzioni**: catene di Yahoo Finance via yfinance (volume, open interest, IV), ultime due scadenze utili.
- **polymarket**: API pubblica Gamma di Polymarket, eventi macro (Fed, inflazione, recessione, dazi, geopolitica).

Le regole sono funzioni pure (testate senza rete); la rete è solo nelle funzioni `scarica_*`.
Uscita: `dati/alternativi/AAAA-MM-GG.json` e `dati/alternativi/ultimo.md`, che il CIO legge nel brief.
Una fonte che non risponde non ferma le altre: finisce in `errori`.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from statistics import NormalDist, median
from typing import Any, Callable, Iterable
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from . import portafoglio
from .config import Config
from .tesi import Registro

UA_PREDEFINITO = "ai-desk/0.1 (github.com/Sbirrondi/ai-desk; uso personale non commerciale)"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SEC_ARCHIVIO = "https://www.sec.gov/Archives/edgar/data/{cik}/{accesso}/{file}"
POLYMARKET = ("https://gamma-api.polymarket.com/events?closed=false&tag_slug={tag}"
              "&order=volume24hr&ascending=false&limit={limite}")

PREDEFINITI: dict[str, Any] = {
    "giorni_insider": 30,
    "max_titoli_insider": 40,
    "max_form4_per_titolo": 15,
    "soglia_acquisto_usd": 100_000,
    "min_insider_cluster": 2,
    "min_valore_cluster_usd": 100_000,
    "min_venditori_grappolo": 3,
    "max_titoli_opzioni": 30,
    "scadenze_opzioni": 3,
    "giorni_scadenza_vol": 30,   # la volatilità per le mosse a mesi si legge sulla scadenza più vicina a questi giorni
    "min_giorni_scadenza_anomalo": 5,
    "min_premio_anomalo_usd": 100_000,
    "dominanza_lato": 3.0,
    "min_volume_anomalo": 1000,
    "rapporto_volume_oi": 3.0,
    "min_volume_totale_pc": 5000,
    "pc_basso": 0.4,
    "pc_alto": 1.5,
    "tag_polymarket": ["fed", "economy", "inflation", "recession", "tariffs", "geopolitics"],
    "min_volume_24h_polymarket": 10_000,
    "soglia_mossa_polymarket": 0.08,
    "min_volume_mossa_polymarket": 50_000,
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("alternativi") or {})}


# ---------------------------------------------------------------- universo

def usa(ticker: str) -> bool:
    """Ticker quotato negli USA nel formato Yahoo: niente suffisso di borsa, indici, cambi o crypto."""
    return bool(re.fullmatch(r"[A-Z]{1,5}", ticker or ""))


def universo(config: Config) -> dict[str, list[str]]:
    """Book e tesi aperte prima, poi la watchlist. Le priorità contano: i limiti tagliano dal fondo."""
    try:
        book = [p.ticker for p in portafoglio.carica(config)]
    except ValueError:
        book = []
    tesi = [t.ticker for t in Registro(config.cartella_tesi).aperte()]
    watch = [w["ticker"] for w in config.watchlist]
    tutti = list(dict.fromkeys(book + tesi + watch))
    return {"book": book, "tesi": tesi, "tutti": tutti, "usa": [t for t in tutti if usa(t)]}


# ---------------------------------------------------------------- insider (Form 4)

def _testo(nodo, percorso: str) -> str:
    trovato = nodo.find(percorso)
    if trovato is None:
        return ""
    valore = trovato.find("value")
    return ((valore.text if valore is not None else trovato.text) or "").strip()


def _float(s: str) -> float | None:
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def leggi_form4(xml: str | bytes) -> list[dict]:
    """Transazioni non derivate di un Form 4: chi, ruolo, codice (P acquisto, S vendita...), azioni, prezzo."""
    radice = ET.fromstring(xml)
    ticker = _testo(radice, "issuer/issuerTradingSymbol").upper()
    emittente = _float(_testo(radice, "issuer/issuerCik"))
    nome_emittente = _testo(radice, "issuer/issuerName")
    nomi, ruoli = [], []
    for own in radice.findall("reportingOwner"):
        nomi.append(_testo(own, "reportingOwnerId/rptOwnerName"))
        rel = own.find("reportingOwnerRelationship")
        if rel is not None:
            if _testo(rel, "isDirector") in ("1", "true"):
                ruoli.append("director")
            if _testo(rel, "isOfficer") in ("1", "true"):
                ruoli.append(_testo(rel, "officerTitle") or "officer")
            if _testo(rel, "isTenPercentOwner") in ("1", "true"):
                ruoli.append("10% owner")
    piano = _testo(radice, "aff10b5One") in ("1", "true") or "10b5-1" in ET.tostring(radice, "unicode").lower()
    righe = []
    for tr in radice.findall("nonDerivativeTable/nonDerivativeTransaction"):
        azioni = _float(_testo(tr, "transactionAmounts/transactionShares"))
        prezzo = _float(_testo(tr, "transactionAmounts/transactionPricePerShare"))
        righe.append({
            "ticker": ticker,
            "cik_emittente": int(emittente) if emittente is not None else None,
            "emittente": nome_emittente,
            "insider": " / ".join(n for n in nomi if n),
            "ruolo": ", ".join(dict.fromkeys(ruoli)),
            "data": _testo(tr, "transactionDate"),
            "codice": _testo(tr, "transactionCoding/transactionCode"),
            "azioni": azioni,
            "prezzo": prezzo,
            "valore_usd": round(azioni * prezzo, 2) if azioni and prezzo else None,
            "piano_10b5_1": piano,
        })
    return righe


def segnali_insider(transazioni: Iterable[dict], oggi: date, p: dict | None = None) -> list[dict]:
    """Regole: acquisti a grappolo (più insider), un acquisto grande, vendite discrezionali a grappolo.

    Contano solo gli acquisti (P) e le vendite (S) sul mercato: premi, esercizi e azioni trattenute per le tasse
    non dicono niente. Le vendite dentro un piano 10b5-1 sono programmate e non contano.
    """
    p = {**PREDEFINITI, **(p or {})}
    inizio = (oggi - timedelta(days=p["giorni_insider"])).isoformat()
    per_titolo: dict[str, list[dict]] = {}
    for t in transazioni:
        if t.get("data", "") >= inizio and t.get("codice") in ("P", "S"):
            per_titolo.setdefault(t["ticker"], []).append(t)
    segnali = []
    for ticker, righe in sorted(per_titolo.items()):
        acquisti = [r for r in righe if r["codice"] == "P"]
        vendite = [r for r in righe if r["codice"] == "S" and not r.get("piano_10b5_1")]
        compratori = sorted({r["insider"] for r in acquisti})
        valore_acq = sum(r["valore_usd"] or 0 for r in acquisti)
        if len(compratori) >= p["min_insider_cluster"] and valore_acq >= p["min_valore_cluster_usd"]:
            segnali.append({"ticker": ticker, "tipo": "acquisti_a_grappolo", "forza": "alta",
                            "insider": compratori, "valore_usd": round(valore_acq),
                            "messaggio": f"{ticker}: {len(compratori)} insider hanno comprato sul mercato in "
                                         f"{p['giorni_insider']} giorni (circa {_usd(valore_acq)})"})
        elif acquisti and max(r["valore_usd"] or 0 for r in acquisti) >= p["soglia_acquisto_usd"]:
            grande = max(acquisti, key=lambda r: r["valore_usd"] or 0)
            segnali.append({"ticker": ticker, "tipo": "acquisto_rilevante", "forza": "media",
                            "insider": [grande["insider"]], "valore_usd": round(grande["valore_usd"]),
                            "messaggio": f"{ticker}: {grande['insider']} ({grande['ruolo'] or 'insider'}) ha "
                                         f"comprato {_usd(grande['valore_usd'])} il {grande['data']}"})
        venditori = sorted({r["insider"] for r in vendite})
        if len(venditori) >= p["min_venditori_grappolo"]:
            valore = sum(r["valore_usd"] or 0 for r in vendite)
            segnali.append({"ticker": ticker, "tipo": "vendite_a_grappolo", "forza": "media",
                            "insider": venditori, "valore_usd": round(valore),
                            "messaggio": f"{ticker}: {len(venditori)} insider hanno venduto fuori da piani "
                                         f"10b5-1 in {p['giorni_insider']} giorni (circa {_usd(valore)})"})
    for x in segnali:
        if x["ticker"] in per_titolo:
            righe = per_titolo[x["ticker"]]
            x["emittente"] = next((r.get("emittente") for r in righe if r.get("emittente")), "")
            x["depositi"] = list(dict.fromkeys(r["url"] for r in righe if r.get("url")))[:3]
    return segnali


def _usd(v: float) -> str:
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f} mln $".replace(".", ",")
    return f"{v / 1000:.0f}k $"


def _sec(url: str, limite: int = 20_000_000) -> bytes:
    ua = os.environ.get("SEC_USER_AGENT") or UA_PREDEFINITO
    richiesta = Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"})
    with urlopen(richiesta, timeout=20) as r:
        dati = r.read(limite + 1)
    if len(dati) > limite:
        raise ValueError("risposta SEC troppo grande")
    time.sleep(0.15)  # la SEC chiede al massimo 10 richieste al secondo
    return dati


def form4_recenti(submissions: dict, oggi: date, giorni: int, massimo: int) -> list[tuple[str, str]]:
    """(numero di accesso senza trattini, file XML) dei Form 4 depositati negli ultimi `giorni`."""
    recenti = submissions.get("filings", {}).get("recent", {})
    inizio = (oggi - timedelta(days=giorni)).isoformat()
    uscita = []
    for forma, accesso, deposito, doc in zip(recenti.get("form", []), recenti.get("accessionNumber", []),
                                             recenti.get("filingDate", []), recenti.get("primaryDocument", [])):
        if forma in ("4", "4/A") and deposito >= inizio and doc:
            uscita.append((accesso.replace("-", ""), doc.rsplit("/", 1)[-1]))
        if len(uscita) >= massimo:
            break
    return uscita


def scarica_insider(tickers: list[str], oggi: date, p: dict, http: Callable[[str], bytes] = _sec) -> list[dict]:
    mappa = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(http(SEC_TICKERS)).values()}
    transazioni = []
    for t in tickers[: p["max_titoli_insider"]]:
        cik = mappa.get(t.replace("-", "."), mappa.get(t))
        if cik is None:
            continue
        sub = json.loads(http(SEC_SUBMISSIONS.format(cik=cik)))
        for accesso, file in form4_recenti(sub, oggi, p["giorni_insider"], p["max_form4_per_titolo"]):
            try:
                url = SEC_ARCHIVIO.format(cik=cik, accesso=accesso, file=file)
                righe = leggi_form4(http(url))
            except ET.ParseError:
                continue
            # L'elenco dei depositi di una società contiene anche i Form 4 in cui è lei a comprare o vendere
            # azioni di altre società: si tengono solo quelli in cui è l'emittente.
            righe = [r for r in righe if r.get("cik_emittente") in (None, cik)]
            for r in righe:
                r["simbolo_form4"] = r["ticker"]
                r["ticker"] = t  # il Form 4 a volte riporta il simbolo vecchio
                r["url"] = url
            transazioni.extend(righe)
    return transazioni


# ---------------------------------------------------------------- opzioni

def max_pain(righe: list[dict]) -> float | None:
    """Strike a cui il valore intrinseco totale delle opzioni aperte è minimo (una sola scadenza)."""
    strike = sorted({r["strike"] for r in righe if r.get("oi")})
    if not strike:
        return None

    def dolore(s: float) -> float:
        return sum((max(0.0, s - r["strike"]) if r["tipo"] == "call" else max(0.0, r["strike"] - s)) * r["oi"]
                   for r in righe if r.get("oi"))
    return min(strike, key=dolore)


def _mid(r: dict) -> float | None:
    bid, ask = r.get("bid") or 0, r.get("ask") or 0
    if bid > 0 and ask >= bid:
        return (bid + ask) / 2
    return r.get("ultimo") or None


def _bs(spot: float, strike: float, anni: float, sigma: float, tipo: str, tasso: float = 0.04) -> float:
    d1 = (math.log(spot / strike) + (tasso + sigma * sigma / 2) * anni) / (sigma * math.sqrt(anni))
    d2 = d1 - sigma * math.sqrt(anni)
    n = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))  # noqa: E731
    if tipo == "call":
        return spot * n(d1) - strike * math.exp(-tasso * anni) * n(d2)
    return strike * math.exp(-tasso * anni) * n(-d2) - spot * n(-d1)


def iv_da_prezzo(prezzo: float | None, spot: float, strike: float, anni: float, tipo: str) -> float | None:
    """Volatilità implicita dal prezzo (bisezione su Black-Scholes). Serve quando Yahoo, fuori orario, azzera bid e
    ask e restituisce IV quasi nulle (il 14/12 alle 05:00 UTC: AAOI 0,1%, NVDA 1,6%)."""
    if not prezzo or not spot or not strike or anni <= 0:
        return None
    basso, alto = 0.01, 5.0
    if not (_bs(spot, strike, anni, basso, tipo) <= prezzo <= _bs(spot, strike, anni, alto, tipo)):
        return None
    for _ in range(60):
        medio = (basso + alto) / 2
        if _bs(spot, strike, anni, medio, tipo) < prezzo:
            basso = medio
        else:
            alto = medio
    return (basso + alto) / 2


IV_MINIMA = 0.05
FASCIA_STRIKE = (0.7, 1.3)


def interpola(punti: list[tuple[float, float]]) -> float | None:
    """IV a |delta| 0,25. Serve un punto esatto o una coppia ai due lati."""
    return _interpola(punti)[0]


def _interpola(punti: list[tuple[float, float]]) -> tuple[float | None, float | None]:
    """(IV a |delta| 0,25, distanza fra i due delta usati). Più sono lontani, più la IV è inventata dalla retta (B-299)."""
    punti = sorted(punti)
    for i, (delta, iv) in enumerate(punti):
        if delta == 0.25:
            return iv, 0.0
        if delta > 0.25 and i:
            d0, iv0 = punti[i - 1]
            return round(iv0 + (iv - iv0) * (0.25 - d0) / (delta - d0), 8), delta - d0
    return None, None


def _senza_skew(punti: dict[str, list]) -> str:
    """Perché lo skew non si calcola: dice il lato e i delta che ci sono."""
    motivi = []
    for lato in ("put", "call"):
        delta = sorted(d for d, _ in punti[lato])
        if not delta:
            motivi.append(f"{lato} senza volatilità leggibile")
        elif interpola(punti[lato]) is None:
            motivi.append(f"{lato} senza strike ai due lati del delta 25 (da {100 * delta[0]:.0f} a {100 * delta[-1]:.0f})")
    return "; ".join(motivi)


def _larghezza(righe: list[dict], spot: float) -> float | None:
    """Mediana del differenziale denaro-lettera, in % del prezzo medio, sugli strike vicini. None se mancano le quotazioni."""
    larghi = [200 * (r["ask"] - r["bid"]) / (r["ask"] + r["bid"]) for r in righe
              if FASCIA_STRIKE[0] * spot <= r["strike"] <= FASCIA_STRIKE[1] * spot
              and (r.get("bid") or 0) > 0 and (r.get("ask") or 0) >= r["bid"]]
    return round(median(larghi), 1) if larghi else None


def _volatilita(spot: float, righe: list[dict], anni: float) -> dict:
    """Skew put meno call e IV media allo strike comune più vicino al denaro."""
    punti = {"put": [], "call": []}
    ivs = {"put": {}, "call": {}}
    for r in righe:
        k, lato, iv = r["strike"], r["tipo"], r.get("iv") or 0
        if not (0 < k and IV_MINIMA <= iv <= 5):
            continue  # Yahoo fuori orario talvolta restituisce IV prossime a zero
        ivs[lato][k] = iv
        d1 = (math.log(spot / k) + (0.04 + iv * iv / 2) * anni) / (iv * math.sqrt(anni))
        delta = NormalDist().cdf(d1 if lato == "call" else -d1)
        punti[lato].append((delta, iv))
    (put, dist_put), (call, dist_call) = _interpola(punti["put"]), _interpola(punti["call"])
    comuni = ivs["put"].keys() & ivs["call"].keys()
    k = min(comuni, key=lambda x: (abs(x - spot), x), default=None)
    affidabile = {"skew_distanza": round(max(dist_put, dist_call), 3)} if put and call else {"skew_motivo": _senza_skew(punti)}
    return {**affidabile, "skew_pp": round(100 * (put - call), 3) if put and call else None,
            "atm_pct": round(50 * (ivs["put"][k] + ivs["call"][k]), 3)
            if k and abs(k / spot - 1) <= 0.05 else None}


def foto(spot: float, righe: list[dict], oggi: date) -> dict:
    if not spot or not math.isfinite(spot) or spot <= 0:
        return {}
    risultato = {}
    for sc in sorted({r["scadenza"] for r in righe}):
        giorni = (date.fromisoformat(sc) - oggi).days
        if giorni <= 0:
            continue
        gruppo = [r for r in righe if r["scadenza"] == sc]
        metriche = _volatilita(spot, gruppo, giorni / 365)
        metriche["spread_pct"] = _larghezza(gruppo, spot)
        aperti = [r["oi"] for r in gruppo if r.get("oi") is not None]
        metriche["oi_quota"] = round(sum(x > 0 for x in aperti) / len(gruppo), 3) if aperti else None
        for campo in ("volume", "oi"):
            for lato in ("put", "call"):
                valori = [r[campo] for r in gruppo if r["tipo"] == lato and r.get(campo) is not None]
                metriche[f"{campo}_{lato}"] = sum(valori) if valori else None
        risultato[sc] = metriche
    return risultato


def iv_al_prezzo(righe: list[dict], spot: float, oggi: date | None = None) -> float | None:
    """Volatilità implicita (% annua) allo strike più vicino al prezzo, media di call e put. `righe`: una sola scadenza."""
    strike = {r["strike"] for r in righe}
    if not strike or not spot:
        return None
    atm = min(sorted(strike), key=lambda s: abs(s - spot))
    anni = max((date.fromisoformat(righe[0]["scadenza"]) - (oggi or date.today())).days, 1) / 365
    ivs = []
    for tipo in ("call", "put"):
        r = next((x for x in righe if x["strike"] == atm and x["tipo"] == tipo), None)
        if not r:
            continue
        iv = r.get("iv") if (r.get("iv") or 0) >= IV_MINIMA else iv_da_prezzo(_mid(r), spot, atm, anni, tipo)
        if iv:
            ivs.append(iv)
    return round(100 * sum(ivs) / len(ivs), 1) if ivs else None


def scadenza_per_vol(scadenze: list[str], giorni: int, oggi: date | None = None) -> str | None:
    """La scadenza più vicina a `giorni` da oggi: le prime sono settimanali e misurano un evento, non l'anno che viene."""
    oggi = oggi or date.today()
    return min(scadenze, key=lambda s: abs((date.fromisoformat(s) - oggi).days - giorni), default=None)


def analizza_catena(ticker: str, spot: float, righe: list[dict], p: dict | None = None,
                    oggi: date | None = None) -> dict:
    """Riassunto di una catena (più scadenze): put/call, IV ATM, movimento atteso, max pain, strike anomali.

    `righe`: dict con scadenza, tipo (call/put), strike, volume, oi, iv (decimale), bid, ask, ultimo.
    """
    p = {**PREDEFINITI, **(p or {})}
    lettura = foto(spot, righe, oggi or date.today())
    for r in righe:
        r["volume"] = r.get("volume") or 0
        r["oi"] = r.get("oi") or 0
    scadenze = sorted({r["scadenza"] for r in righe})
    vol_c = sum(r["volume"] for r in righe if r["tipo"] == "call")
    vol_p = sum(r["volume"] for r in righe if r["tipo"] == "put")
    oi_c = sum(r["oi"] for r in righe if r["tipo"] == "call")
    oi_p = sum(r["oi"] for r in righe if r["tipo"] == "put")
    esito: dict[str, Any] = {
        "ticker": ticker, "spot": spot, "scadenze": scadenze, "lettura": lettura,
        "volume_call": vol_c, "volume_put": vol_p,
        "pc_volume": round(vol_p / vol_c, 2) if vol_c else None,
        "pc_oi": round(oi_p / oi_c, 2) if oi_c else None,
    }
    if scadenze:
        prima = [r for r in righe if r["scadenza"] == scadenze[0]]
        esito["max_pain"] = max_pain(prima)
        strike = sorted({r["strike"] for r in prima})
        if strike and spot:
            atm = min(strike, key=lambda s: abs(s - spot))
            call = next((r for r in prima if r["strike"] == atm and r["tipo"] == "call"), None)
            put = next((r for r in prima if r["strike"] == atm and r["tipo"] == "put"), None)
            esito["strike_atm"] = atm
            esito["iv_atm_pct"] = iv_al_prezzo(prima, spot, oggi)
            prezzi = [_mid(r) for r in (call, put) if r]
            if len(prezzi) == 2 and all(prezzi):
                esito["movimento_atteso_pct"] = round(100 * sum(prezzi) / spot, 1)
                esito["scadenza_movimento"] = scadenze[0]
    anomali = []
    for r in righe:
        # strike lontanissimi dal prezzo (call molto in the money, put a zero) sono sostituzioni di titolo o rumore
        if spot and not FASCIA_STRIKE[0] * spot <= r["strike"] <= FASCIA_STRIKE[1] * spot:
            continue
        if r["volume"] >= p["min_volume_anomalo"] and r["volume"] >= p["rapporto_volume_oi"] * max(r["oi"], 1):
            mid = _mid(r) or 0
            anomali.append({"scadenza": r["scadenza"], "tipo": r["tipo"], "strike": r["strike"],
                            "volume": r["volume"], "oi": r["oi"], "premio_usd": round(r["volume"] * mid * 100)})
    anomali.sort(key=lambda a: a["premio_usd"], reverse=True)
    esito["anomali"] = anomali[:5]
    return esito


def flussi_direzionali(anomali: list[dict], oggi: date | None, p: dict) -> list[dict]:
    """Tiene solo i flussi che dicono qualcosa sul verso (taratura del 13/12, 26 segnali su 33 erano rumore).

    Fuori: scadenze entro `min_giorni_scadenza_anomalo` giorni (gamma del fine settimana e degli 0DTE sugli indici),
    premi sotto `min_premio_anomalo_usd`, e i titoli dove call e put anomale si equivalgono (straddle o coperture):
    resta un lato solo se il suo premio è almeno `dominanza_lato` volte l'altro.
    """
    limite = (oggi + timedelta(days=p["min_giorni_scadenza_anomalo"])).isoformat() if oggi else ""
    validi = [x for x in anomali if x["premio_usd"] >= p["min_premio_anomalo_usd"] and x["scadenza"] >= limite]
    premi = {lato: sum(x["premio_usd"] for x in validi if x["tipo"] == lato) for lato in ("call", "put")}
    for lato, altro in (("call", "put"), ("put", "call")):
        if premi[lato] and premi[lato] >= p["dominanza_lato"] * premi[altro]:
            return [x for x in validi if x["tipo"] == lato]
    return []


def segnali_opzioni(riassunti: Iterable[dict], p: dict | None = None, oggi: date | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    segnali = []
    for a in riassunti:
        t = a["ticker"]
        totale = a["volume_call"] + a["volume_put"]
        pc = a.get("pc_volume")
        if pc is not None and totale >= p["min_volume_totale_pc"] and (pc <= p["pc_basso"] or pc >= p["pc_alto"]):
            verso = "call molto più trattate delle put" if pc <= p["pc_basso"] else "put molto più trattate delle call"
            segnali.append({"ticker": t, "tipo": "put_call_estremo", "forza": "media", "pc_volume": pc,
                            "messaggio": f"{t}: put/call sul volume {_num(pc)} ({verso}, {totale} contratti)"})
        for x in flussi_direzionali(a.get("anomali", []), oggi, p)[:2]:
            segnali.append({**x, "ticker": t, "tipo": f"flusso_anomalo_{x['tipo']}", "lato": x["tipo"], "forza": "media",
                            "messaggio": f"{t}: {x['volume']} {x['tipo']} strike {_num(x['strike'])} scad. "
                                         f"{x['scadenza']} contro {x['oi']} aperte (premio circa "
                                         f"{_usd(x['premio_usd'])})"})
    return segnali


def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def scarica_opzioni(tickers: list[str], p: dict) -> list[dict]:
    import yfinance as yf

    riassunti = []
    for t in tickers[: p["max_titoli_opzioni"]]:
        try:
            tk = yf.Ticker(t)
            scadenze = list(tk.options or [])
            if p.get("solo_quotate"):  # raccolta a mercato aperto: chi scade oggi domattina non c'è più
                scadenze = [s for s in scadenze if s > date.today().isoformat()]
            if not scadenze:
                continue
            spot = float(tk.fast_info["last_price"])
            righe, righe_vol, catene = [], [], {}
            vicine = scadenze[: p["scadenze_opzioni"]]
            mese = scadenza_per_vol(scadenze, p["giorni_scadenza_vol"])
            per_hub = scadenze[: int(p.get("scadenze_catene") or 0)]    # B-281: catene compatte per l'Hub online
            for s in dict.fromkeys([*vicine, mese, *per_hub]):
                try:
                    catena = tk.option_chain(s)
                except Exception:  # noqa: BLE001 - la scadenza in più serve solo alla volatilità: le altre restano buone
                    if s in vicine:
                        raise
                    continue
                if s in per_hub:
                    catene[s] = catena_compatta(catena.calls, catena.puts, spot)
                if s not in vicine and s != mese:
                    continue
                for tipo, tabella in (("call", catena.calls), ("put", catena.puts)):
                    for _, r in tabella.iterrows():
                        riga = {"scadenza": s, "tipo": tipo, "strike": float(r["strike"]),
                                "volume": _intero(r.get("volume")), "oi": _intero(r.get("openInterest")),
                                "iv": _float(r.get("impliedVolatility")), "bid": _float(r.get("bid")),
                                "ask": _float(r.get("ask")), "ultimo": _float(r.get("lastPrice"))}
                        if p.get("solo_quotate") and not (riga["bid"] and riga["ask"]):
                            riga["iv"] = riga["ultimo"] = None  # senza denaro e lettera la volatilità di Yahoo è finta
                        if s in vicine:
                            righe.append(riga)
                        if s == mese:
                            righe_vol.append(riga)
            esito = analizza_catena(t, spot, righe, p)
            if iv := iv_al_prezzo(righe_vol, spot):
                esito["iv_mese_pct"], esito["scadenza_iv_mese"] = iv, mese
            if catene:
                esito["catene"] = catene
            riassunti.append(esito)
        except Exception as e:  # noqa: BLE001 - un titolo senza opzioni non ferma gli altri
            riassunti.append({"ticker": t, "errore": f"{type(e).__name__}: {e}"[:200]})
    return riassunti


# Le put tra il 60% e il 105% del prezzo servono alla griglia della put venduta (desk.opzioni.griglia, strike 70-100%);
# le call vicine al prezzo alla mossa attesa. Colonne: strike, denaro, lettera, volatilità implicita, open interest.
CATENA_PUT = (0.60, 1.05)
CATENA_CALL = (0.90, 1.10)
COLONNE_CATENA = ("strike", "bid", "ask", "impliedVolatility", "openInterest")


def catena_compatta(calls, puts, spot: float) -> dict:
    """Una scadenza in poche righe: {"calls": [[strike, bid, ask, iv, oi], ...], "puts": [...]}."""
    def righe(tabella, fascia):
        out = []
        for r in (tabella.to_dict("records") if hasattr(tabella, "to_dict") else tabella or []):
            k = _float(r.get("strike"))
            if k is not None and fascia[0] * spot <= k <= fascia[1] * spot:
                out.append([_float(r.get(c)) if c != "openInterest" else _intero(r.get(c)) for c in COLONNE_CATENA])
        return out
    return {"calls": righe(calls, CATENA_CALL), "puts": righe(puts, CATENA_PUT)}


def da_compatta(c: dict) -> dict:
    """Il contrario di `catena_compatta`: righe con i nomi di yfinance, come le legge `desk.opzioni.griglia`."""
    return {lato: [dict(zip(COLONNE_CATENA, r)) for r in c.get(lato) or []] for lato in ("calls", "puts")}


# Campi che dipendono dalle quotazioni: a mercato chiuso denaro e lettera sono a zero e la volatilità è spesso finta.
# Volumi, contratti aperti, max pain e flussi restano quelli del mattino, che ha la seduta intera.
CAMPI_VOL = ("iv_atm_pct", "strike_atm", "movimento_atteso_pct", "scadenza_movimento", "iv_mese_pct", "scadenza_iv_mese")
QUALITA_VOL = ("skew_distanza", "skew_motivo", "spread_pct")  # quanto fidarsi dello skew: seguono la lettura da cui viene (B-299)
VOL_APERTA, VOL_MATTINO = "mercato aperto", "mattino"


def volatilita_di(o: dict) -> dict | None:
    """Da un riassunto letto a mercato aperto, solo la parte di volatilità; None se manca quella allo strike vicino."""
    if not o.get("iv_atm_pct"):
        return None
    return {**{k: o[k] for k in CAMPI_VOL if o.get(k) is not None},
            "lettura": {s: {"skew_pp": m.get("skew_pp"), "atm_pct": m.get("atm_pct"), **{k: m[k] for k in QUALITA_VOL if k in m}} for s, m in (o.get("lettura") or {}).items()}}


def con_vol_aperta(opzioni: list[dict], catene: dict | None, giorno: date) -> list[dict]:
    """Sostituisce la volatilità del mattino con quella della raccolta a Wall Street aperta (`dati/opzioni_catene`), se è
    dell'ultima seduta. Un titolo è tutto di un metodo o tutto dell'altro: lo dice `vol_fonte`, con l'ora in `vol_letta_il`."""
    from . import calendario_borse as cb

    creato = str((catene or {}).get("creato") or "")
    fresca = bool(creato) and creato[:10] >= cb.ultima_seduta("XNYS", giorno).isoformat()
    fuori = []
    for o in opzioni:
        v = (((catene or {}).get("catene") or {}).get(o.get("ticker")) or {}).get("vol") if fresca else None
        if "errore" in o:
            fuori.append(o)
        elif v:
            letta = v.get("lettura") or {}
            unita = {s: {**{k: x for k, x in m.items() if k not in QUALITA_VOL}, "skew_pp": None, "atm_pct": None, **letta.get(s, {})}
                     for s, m in (o.get("lettura") or {}).items()}
            fuori.append({**{k: x for k, x in o.items() if k not in CAMPI_VOL}, **{k: v[k] for k in CAMPI_VOL if k in v},
                          "lettura": unita, "vol_fonte": VOL_APERTA, "vol_letta_il": creato})
        else:
            fuori.append({**o, "vol_fonte": VOL_MATTINO})
    return fuori


def catene_salvate(config: Config) -> dict | None:
    try:
        return json.loads((config.cartella_dati / "opzioni_catene" / "ultimo.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def nota_vol(opzioni: list[dict]) -> str:
    """Una riga che dice da dove viene la volatilità."""
    aperte = [o for o in opzioni if o.get("vol_fonte") == VOL_APERTA]
    mattino = [o["ticker"] for o in opzioni if o.get("vol_fonte") == VOL_MATTINO]
    parti = []
    if aperte:
        q = datetime.fromisoformat(aperte[0]["vol_letta_il"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Rome"))
        parti.append(f"Volatilità e mossa attesa lette a Wall Street aperta il {q:%d/%m/%Y} alle {q:%H:%M} (ora di Roma).")
    if mattino:
        chi = f"per {len(mattino)} titol{'o' if len(mattino) == 1 else 'i'} ({', '.join(mattino[:8])}{'…' if len(mattino) > 8 else ''})" if aperte else "per tutti i titoli"
        parti.append(f"Attenzione: {chi} la volatilità è quella letta al mattino, a mercato chiuso, poco affidabile.")
    return " ".join(parti)


def _intero(v) -> int | None:
    f = _float(v)
    return int(f) if f is not None else None


# ---------------------------------------------------------------- Polymarket

def leggi_eventi_polymarket(eventi: list[dict], tag: str, p: dict | None = None) -> list[dict]:
    """Un mercato sì/no per riga: probabilità del sì, variazioni a 1 giorno e 1 settimana, volume a 24 ore."""
    p = {**PREDEFINITI, **(p or {})}
    righe = []
    for ev in eventi:
        for m in ev.get("markets") or []:
            try:
                prezzi = m.get("outcomePrices")
                prezzi = json.loads(prezzi) if isinstance(prezzi, str) else prezzi
                si = float(prezzi[0])
            except (TypeError, ValueError, IndexError, json.JSONDecodeError):
                continue
            volume = _float(m.get("volume24hr")) or 0.0
            if m.get("closed") or volume < p["min_volume_24h_polymarket"]:
                continue
            righe.append({"tag": tag, "evento": ev.get("title", ""), "domanda": m.get("question", ""),
                          "slug": m.get("slug", ""), "prob_si": round(si, 3),
                          "var_1g": _float(m.get("oneDayPriceChange")),
                          "var_1s": _float(m.get("oneWeekPriceChange")),
                          "volume_24h": round(volume), "scadenza": (m.get("endDate") or "")[:10]})
    return righe


def segnali_polymarket(mercati: list[dict], precedenti: dict[str, float] | None = None,
                       p: dict | None = None) -> list[dict]:
    """Mosse grandi in un giorno sui mercati liquidi. Se la fonte non dà la variazione, usa il file di ieri."""
    p = {**PREDEFINITI, **(p or {})}
    precedenti = precedenti or {}
    segnali, visti = [], set()
    for m in mercati:
        if m["slug"] in visti:
            continue
        visti.add(m["slug"])
        var = m.get("var_1g")
        if var is None and m["slug"] in precedenti:
            var = round(m["prob_si"] - precedenti[m["slug"]], 3)
        if var is None or abs(var) < p["soglia_mossa_polymarket"] or m["volume_24h"] < p["min_volume_mossa_polymarket"]:
            continue
        segnali.append({"ticker": None, "tipo": "polymarket_mossa", "forza": "media", "slug": m["slug"],
                        "prob_si": m["prob_si"], "var_1g": var,
                        "messaggio": f"Polymarket «{m['domanda']}»: {round(100 * m['prob_si'])}% "
                                     f"({'+' if var > 0 else ''}{round(100 * var)} punti in un giorno, "
                                     f"volume 24h {_usd(m['volume_24h'])})"})
    return segnali


def _json_url(url: str, limite: int = 5_000_000) -> Any:
    richiesta = Request(url, headers={"User-Agent": UA_PREDEFINITO, "Accept": "application/json"})
    with urlopen(richiesta, timeout=20) as r:
        dati = r.read(limite + 1)
    if len(dati) > limite:
        raise ValueError("risposta troppo grande")
    return json.loads(dati)


def scarica_polymarket(p: dict, http: Callable[[str], Any] = _json_url) -> list[dict]:
    mercati = []
    for tag in p["tag_polymarket"]:
        mercati.extend(leggi_eventi_polymarket(http(POLYMARKET.format(tag=tag, limite=20)), tag, p))
    return mercati


# ---------------------------------------------------------------- insieme

def _precedenti_polymarket(cartella, oggi: date) -> dict[str, float]:
    file = sorted(f for f in cartella.glob("*.json") if f.stem < oggi.isoformat()) if cartella.is_dir() else []
    if not file:
        return {}
    try:
        vecchio = json.loads(file[-1].read_text(encoding="utf-8"))
        return {m["slug"]: m["prob_si"] for m in vecchio.get("polymarket", [])}
    except (ValueError, KeyError, TypeError):
        return {}


def raccogli(config: Config, oggi: date | None = None, sensori: Iterable[str] = ("insider", "opzioni", "polymarket"),
             scrivi: bool = True) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    u = universo(config)
    cartella = config.cartella_dati / "alternativi"
    esito: dict[str, Any] = {"data": oggi.isoformat(),
                             "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "universo_usa": u["usa"], "book": u["book"], "tesi": u["tesi"],
                             "insider": [], "opzioni": [], "polymarket": [], "segnali": [], "errori": {}}
    sensori = set(sensori)
    if "insider" in sensori:
        try:
            tr = scarica_insider(u["usa"], oggi, p)
            esito["insider"] = [t for t in tr if t["codice"] in ("P", "S")]
            esito["segnali"] += segnali_insider(tr, oggi, p)
        except Exception as e:  # noqa: BLE001
            esito["errori"]["insider"] = f"{type(e).__name__}: {e}"[:300]
    if "opzioni" in sensori:
        try:
            # Le tesi e il book precedono la watchlist anche oltre il tetto ordinario.
            obbligatori = set(u["usa"]) & set(u["book"] + u["tesi"])
            limite = max(p["max_titoli_opzioni"], len(obbligatori))
            esito["opzioni"] = scarica_opzioni(u["usa"], {**p, "max_titoli_opzioni": limite})
            from .calendario_borse import wall_street_aperta
            if scrivi and not wall_street_aperta(datetime.now(timezone.utc)):
                esito["opzioni"] = con_vol_aperta(esito["opzioni"], catene_salvate(config), oggi)
            esito["segnali"] += segnali_opzioni([a for a in esito["opzioni"] if "errore" not in a], p, oggi)
        except Exception as e:  # noqa: BLE001
            esito["errori"]["opzioni"] = f"{type(e).__name__}: {e}"[:300]
    if "polymarket" in sensori:
        try:
            esito["polymarket"] = scarica_polymarket(p)
            esito["segnali"] += segnali_polymarket(esito["polymarket"], _precedenti_polymarket(cartella, oggi), p)
        except Exception as e:  # noqa: BLE001
            esito["errori"]["polymarket"] = f"{type(e).__name__}: {e}"[:300]
    etichetta(esito, u)
    if scrivi:
        salva(esito, cartella)
    return esito


def etichetta(esito: dict, u: dict[str, list[str]]) -> dict:
    """Segna i segnali su book e tesi e li mette in ordine: prima il book, poi le tesi, poi la forza."""
    for s in esito["segnali"]:
        s["nel_book"] = s.get("ticker") in u["book"]
        s["con_tesi"] = s.get("ticker") in u["tesi"]
    esito["segnali"].sort(key=lambda s: (not s["nel_book"], not s["con_tesi"], s["forza"] != "alta"))
    return esito


def salva(esito: dict, cartella) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / f"{esito['data']}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")


def in_markdown(e: dict) -> str:
    r = [f"# Sensori alternativi del {e['data']}", "",
         "Fonti gratuite: SEC EDGAR (Form 4), Yahoo Finance (opzioni, ultima seduta), Polymarket (API pubblica).",
         ""]
    r.append("## Segnali")
    if not e["segnali"]:
        r.append("- Nessun segnale oltre le soglie.")
    for s in e["segnali"]:
        dove = " **[book]**" if s.get("nel_book") else (" [tesi]" if s.get("con_tesi") else "")
        fonte = f" ([Form 4]({s['depositi'][0]}))" if s.get("depositi") else ""
        r.append(f"- {s['messaggio']}{dove}{fonte}")
    opz = [a for a in e["opzioni"] if "errore" not in a and a.get("movimento_atteso_pct") is not None]
    if opz:
        r += ["", "## Opzioni: movimento atteso e posizionamento (prima scadenza)", "",
              *([nota_vol(opz), ""] if nota_vol(opz) else []),
              "| Titolo | Scadenza | Mov. atteso | IV ATM | P/C volume | P/C OI | Max pain | Spot |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
        for a in opz:
            r.append(f"| {a['ticker']} | {a.get('scadenza_movimento', '')} | ±{_num(a['movimento_atteso_pct'])}% | "
                     f"{_num(a['iv_atm_pct']) if a.get('iv_atm_pct') else '–'}% | {_num(a['pc_volume']) if a.get('pc_volume') is not None else '–'} | "
                     f"{_num(a['pc_oi']) if a.get('pc_oi') is not None else '–'} | {_num(a['max_pain']) if a.get('max_pain') else '–'} | "
                     f"{_num(round(a['spot'], 2))} |")
    if e["polymarket"]:
        r += ["", "## Polymarket: eventi macro più trattati", ""]
        visti = set()
        for m in sorted(e["polymarket"], key=lambda m: m["volume_24h"], reverse=True):
            if m["slug"] in visti or len(visti) >= 12:
                continue
            visti.add(m["slug"])
            var = f", {'+' if m['var_1g'] > 0 else ''}{round(100 * m['var_1g'])} pt in 1g" if m.get("var_1g") else ""
            r.append(f"- {m['domanda']}: **{round(100 * m['prob_si'])}%**{var} (vol. 24h {_usd(m['volume_24h'])}, "
                     f"scade {m['scadenza']})")
    if e["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
