"""Opzioni, Polymarket e settori letti nel repo pubblico e riportati nel desk privato (B-270).

Giravano solo nelle Actions private, ferme dal 20/12. Sono dati di mercato pubblici, quindi:

- `raccogli(config)` (repo pubblico, `desk sensori-pubblici`): catene di opzioni di tutti i simboli USA di
  `config/simboli_mercato.txt`, in ordine alfabetico e senza dire quali interessano al desk; quote Polymarket sugli
  eventi macro; forza relativa e rotazione dei settori. Scrive `dati/alternativi/ultimo.json` e `dati/settori/ultimo.json`.
- `raccogli_catene(config)` (repo pubblico, `desk catene-opzioni`): le catene per la griglia dell'Hub, solo a Wall Street
  aperta, in `dati/opzioni_catene/ultimo.json`.
- `importa(config, base, http)` (repo privato, dentro `desk mattino-importa`): tiene solo i titoli seguiti, rimette le
  etichette, ricalcola i segnali e scrive i file che il desk legge da sempre.

Gli acquisti e le vendite degli insider no: la SEC rifiuta le Actions pubbliche. Resta l'ultima lettura privata, con la
sua data in `insider_del`, finché le operazioni stanno nella finestra dei segnali.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from . import alternativi as alt
from . import settori as st
from .config import Config

ORIGINE = "repo pubblico"
SCADENZE_CATENE = 8  # come l'Hub: 6 colonne della griglia più 2 di riserva per le scadenze troppo vicine (B-281)
FILE_CATENE = "opzioni_catene/ultimo.json"
QUOTA_MINIMA = 0.25  # sotto, le quotazioni sono quelle vuote del mercato chiuso
GIORNI_SETTORI = 500
IN_PARALLELO = 4


def _errore(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:300]


def _scrivi(f: Path, d: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ---------------------------------------------------------------- repo pubblico

def _opzioni_yahoo(simboli: list[str], p: dict) -> list[dict]:  # pragma: no cover - rete
    with ThreadPoolExecutor(max_workers=IN_PARALLELO) as pool:
        return [r for gruppo in pool.map(lambda t: alt.scarica_opzioni([t], p), simboli) for r in gruppo]


def _prezzi_yahoo(simboli: list[str], dal: date) -> dict:  # pragma: no cover - rete
    from .pagella_sensori import prezzi_yahoo
    return prezzi_yahoo(simboli, dal)


def raccogli(config: Config, oggi: date | None = None, simboli: list[str] | None = None,
             opzioni: Callable[[list[str]], list[dict]] | None = None, polymarket: Callable[[], list[dict]] | None = None,
             prezzi: Callable[[list[str], date], dict] | None = None) -> dict[str, Any]:
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli

    oggi = oggi or date.today()
    p = alt.parametri(config)
    elenco = simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)
    usa = sorted(t for t in dict.fromkeys(elenco) if alt.usa(t))
    esito: dict[str, Any] = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                             "opzioni": [], "senza_catena": 0, "polymarket": [], "errori": {}}
    try:
        lette = (opzioni or (lambda s: _opzioni_yahoo(s, p)))(usa)
        esito["opzioni"] = [r for r in lette if "errore" not in r and r.get("scadenze")]
        esito["senza_catena"] = len(usa) - len(esito["opzioni"])
        if usa and not esito["opzioni"]:
            esito["errori"]["opzioni"] = "nessuna catena letta: " + str(next((r["errore"] for r in lette if "errore" in r), "vuote"))
    except Exception as e:  # noqa: BLE001 - una fonte che cade non ferma le altre
        esito["errori"]["opzioni"] = _errore(e)
    try:
        esito["polymarket"] = (polymarket or (lambda: alt.scarica_polymarket(p)))()
    except Exception as e:  # noqa: BLE001
        esito["errori"]["polymarket"] = _errore(e)
    _scrivi(config.cartella_dati / "alternativi" / "ultimo.json", esito)
    errori = dict(esito["errori"])
    try:
        imp = st.impostazioni(config)
        if not imp["elenco"]:
            raise ValueError("manca l'elenco dei settori")
        chiusure = (prezzi or _prezzi_yahoo)(st.simboli(imp), oggi - timedelta(days=GIORNI_SETTORI))
        # la barra di oggi, se c'è, è di una seduta non finita
        chiusure = {t: {g: v for g, v in s.items() if g < oggi} for t, s in chiusure.items()}
        misura = st._json(st.misura(chiusure, imp, oggi))
        misura["coperti"], misura["simboli"] = sum(1 for s in chiusure.values() if s), len(st.simboli(imp))
        _scrivi(config.cartella_dati / "settori" / "ultimo.json", misura)
    except Exception as e:  # noqa: BLE001
        errori["settori"] = _errore(e)
    return {**esito, "errori": errori}


def _quota_quotate(catene: dict) -> float:
    """Quota delle put con denaro e lettera veri: a mercato chiuso Yahoo dà quasi solo zeri (3,5% il 24/12 alle 13:04 UTC)."""
    put = [r for c in catene.values() for s in c["scadenze"].values() for r in s["puts"]]
    return sum(1 for r in put if r[1] and r[2] and r[2] >= r[1]) / len(put) if put else 0.0


def raccogli_catene(config: Config, adesso: Callable[[], datetime] | None = None, simboli: list[str] | None = None,
                    opzioni: Callable[[list[str]], list[dict]] | None = None) -> dict[str, Any]:
    """Repo pubblico, `desk catene-opzioni`: catene di tutti i simboli USA dell'elenco, a Wall Street aperta (B-281).
    A mercato chiuso, o con troppe quotazioni vuote, il file buono di prima resta com'è."""
    from .calendario_borse import wall_street_aperta
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli

    adesso = adesso or (lambda: datetime.now(timezone.utc))
    inizio = adesso()
    if not wall_street_aperta(inizio):
        return {"scritto": False, "motivo": "Wall Street è chiusa"}
    p = {**alt.parametri(config), "scadenze_catene": SCADENZE_CATENE, "solo_quotate": True}
    elenco = simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)
    usa = sorted(t for t in dict.fromkeys(elenco) if alt.usa(t))
    lette = (opzioni or (lambda s: _opzioni_yahoo(s, p)))(usa)
    catene = {o["ticker"]: {"spot": o.get("spot"), "scadenze": o["catene"], "vol": alt.volatilita_di(o)}
              for o in lette if o.get("catene")}
    quota, ora = _quota_quotate(catene), adesso()
    esito = {"scritto": False, "titoli": len(catene), "su": len(usa), "quota_quotate": round(quota, 3)}
    if not wall_street_aperta(ora):
        return {**esito, "motivo": "Wall Street ha chiuso durante la raccolta"}
    if quota < QUOTA_MINIMA or len(catene) < len(usa) / 2:
        # Conta l'ora di avvio della raccolta, anche quando il giro dura diversi minuti.
        ny = inizio.astimezone(ZoneInfo("America/New_York"))
        apertura = ny.replace(hour=9, minute=30, second=0, microsecond=0)
        fonte_guasta = not usa or (lette and all(o.get("errore") for o in lette))
        if not fonte_guasta and ny - apertura < timedelta(minutes=20):
            return {**esito, "motivo": "borsa appena aperta, si riprova al prossimo giro", "guasto": False}
        return {**esito, "motivo": "troppe quotazioni vuote", "guasto": True}
    _scrivi(config.cartella_dati / FILE_CATENE, {"data": ora.date().isoformat(), "creato": ora.strftime("%Y-%m-%dT%H:%MZ"),
                                                 "quota_quotate": round(quota, 3), "catene": catene})
    return {**esito, "scritto": True}


# ---------------------------------------------------------------- ritorno nel privato

def _ultimi_insider(cartella: Path) -> tuple[list[dict], str | None]:
    """Operazioni degli insider dell'ultimo file che le ha, e il giorno in cui erano state lette davvero."""
    for f in sorted(cartella.glob("????-??-??.json"), reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("insider"):
            return d["insider"], d.get("insider_del") or d.get("data") or f.stem
    return [], None


def _alternativi(config: Config, d: dict) -> str | None:
    """Scrive il file del giorno; None se il privato ha già letto da sé o ha un giorno più recente."""
    cartella = config.cartella_dati / "alternativi"
    if not d.get("opzioni") and not d.get("polymarket"):
        raise ValueError("; ".join(f"{k}: {v}" for k, v in (d.get("errori") or {}).items()) or "file pubblico vuoto")
    giorno = date.fromisoformat(d["data"])
    fatti = sorted(f.stem for f in cartella.glob("????-??-??.json"))
    if fatti and fatti[-1] > d["data"]:
        return None
    oggi_file = cartella / f"{d['data']}.json"
    if oggi_file.is_file() and json.loads(oggi_file.read_text(encoding="utf-8")).get("origine") != ORIGINE:
        return None
    p, u = alt.parametri(config), alt.universo(config)
    seguiti = {t: i for i, t in enumerate(u["usa"])}  # book, poi tesi, poi watchlist, come la lettura privata
    opzioni = sorted((o for o in d.get("opzioni") or [] if o.get("ticker") in seguiti), key=lambda o: seguiti[o["ticker"]])
    opzioni = alt.con_vol_aperta(opzioni, alt.catene_salvate(config), giorno)
    insider, letti = _ultimi_insider(cartella)
    dal = (giorno - timedelta(days=p["giorni_insider"])).isoformat()
    insider = [x for x in insider if str(x.get("data") or "") >= dal]
    errori = dict(d.get("errori") or {})
    errori["insider"] = ("la SEC non risponde dalle Actions pubbliche; ultima lettura "
                         + (f"{date.fromisoformat(letti):%d/%m/%Y}" if letti else "mai fatta"))
    esito = {"data": d["data"], "creato": d.get("creato"), "origine": ORIGINE, "universo_usa": u["usa"], "book": u["book"],
             "tesi": u["tesi"], "insider": insider, "insider_del": letti, "opzioni": opzioni,
             "polymarket": d.get("polymarket") or [], "errori": errori,
             "segnali": alt.segnali_insider(insider, giorno, p) + alt.segnali_opzioni(opzioni, p, giorno)
             + alt.segnali_polymarket(d.get("polymarket") or [], alt._precedenti_polymarket(cartella, giorno), p)}
    alt.salva(alt.etichetta(esito, u), cartella)
    n = len(opzioni)
    return f"sensori di opzioni e Polymarket ({n} caten{'a' if n == 1 else 'e'})"


def catene_hub(config: Config, d: dict) -> int:
    """Le catene dei titoli USA seguiti, per l'Hub online quando Yahoo e CBOE non le danno al server (B-281).
    Scrive il file solo se la raccolta pubblica è più recente; restituisce quante."""
    seguiti = set(alt.universo(config)["usa"])  # book, tesi e watchlist
    catene = {t: c for t, c in (d.get("catene") or {}).items() if t in seguiti}
    f = config.cartella_dati / FILE_CATENE
    if not catene or (f.is_file() and json.loads(f.read_text(encoding="utf-8")).get("creato", "") >= d["creato"]):
        return 0
    _scrivi(f, {"data": d["data"], "creato": d["creato"], "origine": ORIGINE, "catene": catene})
    return len(catene)


def importa(config: Config, base: str, http: Callable[[str], bytes]) -> tuple[list[str], dict[str, str]]:
    """Restituisce (fonti riportate, errori). Un file che manca o è vuoto lascia quello di prima, con la sua data."""
    fatte, errori = [], {}
    nome = "sensori di opzioni e Polymarket"
    try:  # prima dei sensori, che ne prendono la volatilità
        d = json.loads(http(f"{base}dati/{FILE_CATENE}").decode("utf-8"))
        if n := catene_hub(config, d):
            fatte.append(f"catene di opzioni per l'Hub ({n})")
    except Exception as e:  # noqa: BLE001
        errori["catene di opzioni"] = _errore(e)
    try:
        d = json.loads(http(base + "dati/alternativi/ultimo.json").decode("utf-8"))
        if riga := _alternativi(config, d):
            fatte.append(riga)
            from . import sensore_opzioni  # variazioni dall'ultima raccolta: serve il file appena scritto
            sensore_opzioni.raccogli(config, date.fromisoformat(d["data"]))
    except Exception as e:  # noqa: BLE001 - il mattino va avanti
        errori[nome] = _errore(e)
    try:
        d = json.loads(http(base + "dati/settori/ultimo.json").decode("utf-8"))
        f = config.cartella_dati / "settori" / "ultimo.json"
        prima = json.loads(f.read_text(encoding="utf-8")).get("al") if f.is_file() else None
        if d.get("settori") and (not prima or str(d["al"]) >= prima):
            _scrivi(f, d)
            fatte.append("settori")
    except Exception as e:  # noqa: BLE001
        errori["settori"] = _errore(e)
    return fatte, errori
