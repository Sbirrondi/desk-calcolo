"""Chiusure del mattino pubblicate dal repo pubblico dei calcoli (desk-calcolo).

Dal 20/12/2026 le Actions del repo privato sono ferme (quota finita) e il container di Claude non raggiunge
Yahoo. Il repo pubblico scarica ogni mattina le chiusure di un elenco di simboli (watchlist, mercati, tesi,
simulati: solo simboli, mai quantità o pesi) in `dati/mercato/chiusure.json`; il desk privato le legge da
raw.githubusercontent.com con `FontePubblica` (variabile `DESK_FONTE=pubblica`).
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .dati import Quotazione, Scheda, _pct

log = logging.getLogger(__name__)

URL_PREDEFINITO = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/dati/mercato/chiusure.json"
FILE_SIMBOLI = Path("config") / "simboli_mercato.txt"
URL_SIMBOLI = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/config/simboli_mercato.txt"
FILE_CHIUSURE = Path("dati") / "mercato" / "chiusure.json"
FILE_BARRE = Path("dati") / "mercato" / "barre.json"  # massimi e minimi per la scheda tecnica (ATR)
URL_BARRE = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/dati/mercato/barre.json"
GIORNI_STORIA = 760  # ~2 anni di sedute: il modello a fattori del book (desk rischio) li usa
_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}\d")


# ------------------------------------------------------------------ lato privato: quali simboli

def simboli(config) -> list[str]:
    """Gli stessi simboli che chiede `desk dati`, in ordine alfabetico (non si capisce cosa è nel book)."""
    from . import filoni, fondamentali, ingressi, paper, portafoglio, sconto_holding, simulati, tesorerie
    from .tesi import Registro

    tutti = [m["ticker"] for m in config.mercato] + [w["ticker"] for w in config.watchlist]
    tutti += list((config.dati.get("chiusure_pubbliche") or {}).get("simboli_extra") or [])
    tutti += [t.ticker for t in Registro(config.cartella_tesi).aperte()]
    tutti += [v["ticker"] for v in ingressi.leggi(config.radice)[0]]  # liste d'attesa (B-196)
    tutti += list(paper.simboli_trade(config.radice))  # idee su carta, comprese le due gambe delle coppie (24/12)
    tutti += filoni.simboli(config.radice)  # previsioni del filone revisioni e loro indici (B-205)
    tutti += sconto_holding.simboli_da_scaricare(config.radice)  # holding e loro quote (B-212)
    tutti += tesorerie.simboli_da_scaricare(config.radice)  # società con cripto in cassa e la moneta (B-253)
    tutti += fondamentali.cambi(config)  # DCF e multipli di chi fa i conti in altra valuta (B-267)
    for nomi in ((config.dati.get("tecnica") or {}).get("adr") or {}).values():  # stime dall'ADR della scheda tecnica
        tutti += [nomi.get("adr") or "", nomi.get("cambio") or ""]
    try:
        tutti += simulati.simboli(config)
    except (ValueError, OSError) as exc:
        log.warning("Portafogli simulati non letti: %s", exc)
    try:
        posizioni = portafoglio.carica(config)
        tutti += portafoglio.simboli(posizioni, portafoglio.base(config))
        tutti += [p.sottostante for p in posizioni if getattr(p, "sottostante", None)]
    except ValueError as exc:
        log.warning("Book non letto: %s", exc)
    return sorted({t.strip() for t in tutti if t and t.strip() and not _ISIN.fullmatch(t.strip())})


def elenco_in_rete() -> list[str]:  # pragma: no cover - rete
    with urllib.request.urlopen(URL_SIMBOLI, timeout=30) as r:
        return _righe_simboli(r.read().decode("utf-8"))


def _righe_simboli(testo: str) -> list[str]:
    return [r.strip() for r in testo.splitlines() if r.strip() and not r.lstrip().startswith("#")]


def mancanti(config, pubblico: list[str]) -> dict[str, list[str]]:
    """{simbolo che il desk segue ma l'elenco pubblico non ha: idee su carta che lo usano}: senza, l'idea non si misura."""
    from . import paper

    da_idee = paper.simboli_trade(config.radice)
    return {t: da_idee.get(t, []) for t in simboli(config) if t not in set(pubblico)}


def avviso_mancanti(mancano: dict[str, list[str]]) -> str:
    if not mancano:
        return ""
    return ("Senza prezzi, mancano dall'elenco pubblico: "
            + ", ".join(t + (f" ({', '.join(idee)})" if idee else "") for t, idee in mancano.items())
            + "\nRimedio: `desk simboli-pubblici --cartella <clone di desk-calcolo> --aggiungi`, PR nel repo pubblico, "
              "poi avviare chiusure.yml.")


# ------------------------------------------------------------------ lato pubblico: scarico e file

def quotazione(ticker: str, chiusure: dict[str, float], valuta: str | None = None) -> Quotazione:
    """Stessa regola di YahooFinance.quotazioni: ultima chiusura e variazioni a 1, 5 e 21 sedute."""
    serie = [(g, v) for g, v in sorted(chiusure.items()) if v is not None]
    if not serie:
        return Quotazione(ticker=ticker, errore="nessun dato")
    valori = [v for _, v in serie]
    ultimo = valori[-1]

    def indietro(n: int) -> float | None:
        return valori[-1 - n] if len(valori) > n else None

    return Quotazione(ticker=ticker, prezzo=round(ultimo, 4), data=serie[-1][0],
                      var_1g_pct=_pct(ultimo, indietro(1)), var_5g_pct=_pct(ultimo, indietro(5)),
                      var_1m_pct=_pct(ultimo, indietro(21)), valuta=valuta)


def componi(serie: dict[str, dict[str, Any]], ora: datetime | None = None) -> dict:
    """serie: simbolo → {"chiusure": {data: valore}, "valuta": ..., "errore": ...}."""
    ora = ora or datetime.now(timezone.utc)
    ok = sum(1 for s in serie.values() if s.get("chiusure"))
    return {"generato": ora.isoformat(timespec="seconds"), "fonte": "Yahoo Finance (chiusure non rettificate)",
            "simboli_ok": ok, "simboli_totali": len(serie), "simboli": serie}


SOGLIA_VECCHI = 0.20  # oltre questa quota di simboli fermi il giro delle chiusure non è riuscito
SEMPRE_FRESCHI = ("SPY",)  # se questi sono fermi, il giro non è riuscito comunque


def in_ritardo(ticker: str, chiusure: dict[str, float], oggi: date) -> bool:
    """L'ultima chiusura è prima dell'ultima seduta della borsa del titolo (calendario_borse) prima di `oggi`."""
    if not chiusure:
        return False
    from . import calendario_borse as cb

    finite = [g for g in chiusure if g < oggi.isoformat()]  # di giorno c'è già la barra di oggi: non dice che ieri ci sia
    attesa = cb.ultima_seduta(cb.borsa(ticker), oggi)
    return not finite or date.fromisoformat(max(finite)) < attesa


def vecchi(dati: dict, oggi: date) -> dict:
    """Simboli con dati ma fermi a prima dell'ultima seduta; `bloccante` se tocca SPY o oltre il 20% dei simboli."""
    con_dati = {t: s for t, s in dati["simboli"].items() if s.get("chiusure")}
    fermi = sorted(t for t, s in con_dati.items() if in_ritardo(t, s["chiusure"], oggi))
    bloccante = any(t in fermi for t in SEMPRE_FRESCHI) or (bool(con_dati) and len(fermi) / len(con_dati) > SOGLIA_VECCHI)
    return {"vecchi": fermi, "bloccante": bool(bloccante)}


def _storia_yahoo(ticker: str, dal: date) -> dict[str, Any]:  # pragma: no cover - rete
    import yfinance as yf

    tk = yf.Ticker(ticker)
    storia = tk.history(start=dal.isoformat(), auto_adjust=False)
    from . import backtest as bt  # 22/12: Yahoo lascia vuote alcune chiusure europee recenti, le orarie ci sono

    storia = bt.cambio_yahoo(ticker, storia)  # la «chiusura» dei cambi di Yahoo è il prezzo di inizio giornata
    if bt._future(ticker):  # la sera, a New York, la barra di oggi ha già il prezzo della seduta di domani
        storia = storia.loc[bt.senza_seduta_aperta(ticker, storia["Close"], datetime.now(timezone.utc)).index]
    chiusure = {g.date().isoformat(): round(float(v), 6) for g, v in storia["Close"].dropna().items()}
    estremi = {g.date().isoformat(): [round(float(h), 6), round(float(lo), 6)]
               for g, h, lo in zip(storia.index, storia["High"], storia["Low"])
               if g.date().isoformat() in chiusure and h == h and lo == lo}
    valuta = (getattr(tk, "history_metadata", None) or {}).get("currency")
    out = {"chiusure": chiusure, "estremi": estremi, "valuta": valuta if isinstance(valuta, str) and valuta else None}
    if "Dividends" in storia:  # per azione, nel giorno dello stacco: li usano i portafogli simulati
        stacchi = {g.date().isoformat(): round(float(v), 6) for g, v in storia["Dividends"].items() if v and v == v}
        out |= {"dividendi": stacchi} if stacchi else {}
    # 23/12: anche negli USA la barra giornaliera del 22/12 mancava alle 04:23 UTC: si rammenda dalle orarie solo se
    # l'ultima chiusura è prima dell'ultima seduta attesa.
    if chiusure and (bt._europeo(ticker) or in_ritardo(ticker, chiusure, datetime.now(timezone.utc).date())):
        import pandas as pd

        s = bt.rammenda_yahoo(ticker, pd.Series({pd.Timestamp(k): v for k, v in chiusure.items()}), forza=True)
        stimate = s.attrs.get("rammendate") or []
        if stimate:
            out["chiusure"] = {d.date().isoformat(): round(float(v), 6) for d, v in s.items()}
            out["stimate"] = stimate
    return out


def scarica(elenco: list[str], oggi: date | None = None, storia: Callable[[str, date], dict] | None = None,
            giorni: int = GIORNI_STORIA) -> dict:
    """Scarica la storia di ogni simbolo; un simbolo che fallisce non ferma gli altri."""
    oggi = oggi or date.today()
    storia = storia or _storia_yahoo
    dal = oggi - timedelta(days=giorni)
    serie: dict[str, dict[str, Any]] = {}
    for t in dict.fromkeys(elenco):
        try:
            s = storia(t, dal)
            serie[t] = s if s.get("chiusure") else {**s, "errore": "nessun dato"}
        except Exception as exc:  # la fonte gratuita a volte fallisce
            serie[t] = {"chiusure": {}, "errore": f"{type(exc).__name__}: {exc}"[:200]}
    return componi(serie)


def separa_barre(dati: dict) -> tuple[dict, dict]:
    """Dal risultato di `scarica`: (chiusure senza gli estremi, barre {simbolo: {data: [massimo, minimo, chiusura]}}).
    Le barre stanno in un file a parte perché `FontePubblica` legge le chiusure tutte insieme ogni mattina."""
    chiusure = {**dati, "simboli": {}}
    barre: dict[str, dict[str, list]] = {}
    for t, s in (dati.get("simboli") or {}).items():
        s = dict(s)
        estremi = s.pop("estremi", None) or {}
        chiusure["simboli"][t] = s
        righe = {g: [*estremi[g], c] for g, c in (s.get("chiusure") or {}).items() if g in estremi}
        if righe:
            barre[t] = righe
    return chiusure, {"generato": dati.get("generato"), "fonte": "Yahoo Finance (massimo, minimo, chiusura)",
                      "simboli": barre}


def barre_da_file(dati: dict) -> Callable[[str], "Any"]:
    """Per `desk tecnica`: ticker → DataFrame con colonne high, low, close, come le barre di Yahoo."""
    import pandas as pd

    def scarica(ticker: str):
        righe = (dati.get("simboli") or {}).get(ticker)
        if not righe:
            raise ValueError("simbolo non presente nelle barre pubbliche")
        giorni = sorted(righe)
        return pd.DataFrame([righe[g] for g in giorni], columns=["high", "low", "close"],
                            index=pd.to_datetime(giorni))
    return scarica


def conserva(dati: dict, barre: dict, dati_prima: dict, barre_prima: dict, giorni: int = 10) -> list[str]:
    """Rimette le sedute finite che il file di prima aveva e che lo scarico nuovo ha perso (23/12: Yahoo di sera non dava più il 22/12
    per 162 simboli) o ha solo stimato. Solo se l'ultima chiusura comune precedente è la stessa: dopo un frazionamento i livelli cambiano."""
    if not dati_prima.get("generato"):
        return []
    fino, rimesse = str(dati_prima["generato"])[:10], []
    dal = (date.fromisoformat(fino) - timedelta(days=giorni)).isoformat()
    for t, s in (dati.get("simboli") or {}).items():
        v = (dati_prima.get("simboli") or {}).get(t) or {}
        nuove, vecchie = s.get("chiusure") or {}, v.get("chiusure") or {}
        stimate, stimate_prima = set(s.get("stimate") or []), set(v.get("stimate") or [])
        for g in sorted(vecchie):
            if not dal <= g < fino or (g in nuove and (g not in stimate or g in stimate_prima)):
                continue
            comuni = [x for x in nuove if x < g and x in vecchie and x not in stimate and x not in stimate_prima]
            if not comuni or abs(nuove[max(comuni)] / vecchie[max(comuni)] - 1) > 0.001:
                continue
            nuove[g] = vecchie[g]
            rimesse.append(f"{t} {g}")
            if g in stimate_prima:  # stimata dalle orarie: resta segnata come tale
                s["stimate"] = sorted({*(s.get("stimate") or []), g})
            elif g in stimate:
                s["stimate"] = [x for x in s["stimate"] if x != g]
            riga = ((barre_prima.get("simboli") or {}).get(t) or {}).get(g)
            if riga:
                barre.setdefault("simboli", {}).setdefault(t, {})[g] = riga
    return rimesse


def leggi_simboli(percorso: Path) -> list[str]:
    return _righe_simboli(percorso.read_text(encoding="utf-8"))


def scrivi(dati: dict, percorso: Path) -> Path:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n",
                        encoding="utf-8")
    return percorso


# ------------------------------------------------------------------ lato privato: la fonte

def in_csv(dati: dict, cartella: Path) -> list[str]:
    """Ogni simbolo con chiusure in `<cartella>/<simbolo>.csv` (Date, Close), il formato di `backtest.storico_csv`:
    `desk paper --csv` gira così anche dal container, dove Yahoo non risponde (B-124)."""
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    scritti = []
    for simbolo, s in sorted((dati.get("simboli") or {}).items()):
        righe = [(g, v) for g, v in sorted((s.get("chiusure") or {}).items()) if v is not None]
        if not righe or "/" in simbolo:
            continue
        (cartella / f"{simbolo}.csv").write_text("Date,Close\n" + "".join(f"{g},{v}\n" for g, v in righe),
                                                 encoding="utf-8")
        scritti.append(simbolo)
    return scritti


def _leggi_url(url: str) -> dict:  # pragma: no cover - rete
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}),
                                timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


class FontePubblica:
    """FonteDati che legge il file del repo pubblico (scaricato una volta sola)."""

    def __init__(self, url: str | None = None, leggi: Callable[[str], dict] | None = None,
                 dati: dict | None = None):
        self.url = url or os.environ.get("DESK_URL_CHIUSURE") or URL_PREDEFINITO
        self._leggi = leggi or _leggi_url
        self._dati = dati

    @property
    def dati(self) -> dict:
        if self._dati is None:
            self._dati = self._leggi(self.url)
            log.info("Chiusure pubbliche del %s (%s/%s simboli)", self._dati.get("generato"),
                     self._dati.get("simboli_ok"), self._dati.get("simboli_totali"))
        return self._dati

    def _serie(self, ticker: str) -> dict:
        return (self.dati.get("simboli") or {}).get(ticker) or {}

    def quotazioni(self, tickers: list[str]) -> dict[str, Quotazione]:
        out = {}
        for t in dict.fromkeys(tickers):
            s = self._serie(t)
            if not s:
                out[t] = Quotazione(ticker=t, errore="simbolo non presente nel file pubblico")
            elif not s.get("chiusure"):
                out[t] = Quotazione(ticker=t, errore=s.get("errore") or "nessun dato")
            else:
                out[t] = quotazione(t, s["chiusure"], s.get("valuta"))
        return out

    def chiusure(self, ticker: str, dal: date) -> dict[date, float]:
        serie = self._serie(ticker).get("chiusure") or {}
        return {date.fromisoformat(g): float(v) for g, v in serie.items() if date.fromisoformat(g) >= dal}

    def scheda(self, ticker: str) -> Scheda:
        return Scheda(ticker=ticker, quotazione=self.quotazioni([ticker])[ticker],
                      errore="profilo e notizie non disponibili dalla fonte pubblica")
