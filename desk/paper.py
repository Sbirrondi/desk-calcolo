"""Campionato di paper trading del desk (B-005, esteso su richiesta del PM il 13/12).

Tre leghe, 1.000 € virtuali per concorrente, nessun ordine vero:
- **promosse**: strategie con verdetto PROMOSSA del motore e «paper trading» nella riga dello stato (decisione del
  quant);
- (anche i portafogli di strategie con `componenti:`, con i parametri di ogni componente fissati al primo giorno);
- **da rivedere**: strategie con lo stato «da rivedere» (barre giornaliere): gareggiano per guadagnarsi la promozione;
- **trade del desk**: le proposte discrezionali di `idee/trade/` con un blocco ```paper``` (entrata, stop, obiettivo,
  scadenza).

Al primo giorno si fissano in `dati/paper/registro.json` la data di partenza e i parametri (l'ultima scelta della
walk-forward): da lì niente più ottimizzazione. Ogni giorno lavorativo il risultato si ricalcola dal giorno dopo la
partenza con lo stesso motore del backtest (niente look-ahead). Chi esce dalle leghe resta «sospeso» con il risultato
congelato. Rendimenti nella valuta dello strumento (cambio escluso, dichiarato).
"""

from __future__ import annotations

import copy
import json
import math
import re
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from . import backtest as bt
from . import combinata as cb
from . import contributo_nucleo
from . import costi_reali
from . import mappa_costi
from . import portafogli as pf
from .combinata import StrategiaCombinata
from .config import Config

CAPITALE = 1000.0
STATO = re.compile(r"Stato:\s*(.*)$", re.M)
BLOCCO_PAPER = re.compile(r"```paper\s*\n(.*?)```", re.S)
LEGHE = {"promosse": "Promosse", "da_rivedere": "Da rivedere (in prova per la promozione)",
         "trade": "Trade del desk"}
SEDUTE_MINIME_SHARPE = 20
MESI_FUTURE = "FGHJKMNQUVXZ"  # codici dei mesi di consegna, da gennaio a dicembre
CONTRATTO = re.compile(r"(?P<radice>[A-Z0-9]{1,3})(?P<mese>[FGHJKMNQUVXZ])(?P<anno>\d{2})\.(?P<borsa>CMX|NYM|CBT|CME)")


# ---------------------------------------------------------------- chi gareggia

def _lega_strategia(testo: str) -> str | None:
    stato = STATO.search(testo)
    if not stato or not bt.BLOCCO.search(testo):
        return None
    s = stato.group(1).lower()
    if "paper trading" in s and "**Verdetto: PROMOSSA**" in testo:
        return "promosse"
    if s.startswith("da rivedere") and "barre: ora" not in testo:  # il paper è solo su barre giornaliere
        return "da_rivedere"
    return None


def candidate(radice: Path) -> dict[str, tuple[str, Path]]:
    """{nome: (lega, file)} per strategie e trade."""
    fuori = {}
    for f in sorted((radice / "idee" / "strategie").glob("*.md")):
        lega = _lega_strategia(f.read_text(encoding="utf-8"))
        if lega:
            fuori[f.stem] = (lega, f)
    for f in sorted((radice / "idee" / "trade").glob("*.md")):
        testo = f.read_text(encoding="utf-8")
        stato = STATO.search(testo)
        chiuso = stato and re.match(r"\s*(scartat|chius|annullat)", stato.group(1).lower())
        if BLOCCO_PAPER.search(testo) and not chiuso:
            fuori[f.stem] = ("trade", f)
    return fuori


def leggi_trade(testo: str) -> dict:
    m = BLOCCO_PAPER.search(testo)
    if not m:
        raise ValueError("Manca il blocco ```paper```")
    d = yaml.safe_load(m.group(1)) or {}
    ammessi = {"ticker", "lato", "entrata", "valida_giorni", "stop", "obiettivo", "scadenza", "costi_bps",
               "coppia", "beta", "strumento_ue", "contratto"}
    extra = set(d) - ammessi
    if extra:
        raise ValueError(f"Campi non ammessi nel blocco paper: {', '.join(sorted(extra))}")
    if not d.get("ticker") or d.get("lato", "long") not in ("long", "short"):
        raise ValueError("Servono ticker e lato long|short")
    d.setdefault("lato", "long")
    d.setdefault("valida_giorni", 10)
    d.setdefault("costi_bps", 10)
    if d.get("coppia") and d.get("beta") is None:
        raise ValueError("Una coppia vuole anche beta")
    if d.get("contratto"):
        controlla_contratto(d)
    return d


def controlla_contratto(d: dict) -> None:
    """Il future continuo di Yahoo (`HG=F`) mescola due scadenze a fine contratto: con `contratto` il trade si misura su
    una scadenza sola. Deve essere dello stesso future e trattare ancora alla scadenza del trade: chi scade nel mese
    prima della consegna (energia, .NYM) ha due settimane di margine in più."""
    nome, radice_continuo = str(d["contratto"]), str(d["ticker"]).removesuffix("=F")
    m = CONTRATTO.fullmatch(nome)
    if not m or not str(d["ticker"]).endswith("=F") or m["radice"] != radice_continuo or d.get("coppia"):
        raise ValueError(f"contratto {nome}: serve una scadenza dello stesso future, per esempio HGH27.CMX per HG=F")
    if d.get("scadenza"):
        ultimo = pd.Timestamp(2000 + int(m["anno"]), MESI_FUTURE.index(m["mese"]) + 1, 1)
        if m["borsa"] == "NYM":
            ultimo -= pd.Timedelta(days=14)
        if pd.Timestamp(d["scadenza"]) >= ultimo:
            raise ValueError(f"contratto {nome}: scade prima del trade ({d['scadenza']}), serve una scadenza più lontana")


def simbolo_prezzi(t: dict) -> str:
    """Il simbolo delle chiusure che misurano il trade: il contratto preciso se c'è, altrimenti il ticker."""
    return str(t.get("contratto") or t["ticker"])


def simboli_trade(radice: Path) -> dict[str, list[str]]:
    """{simbolo: idee in idee/trade/ ancora vive che lo usano}, con le due gambe delle coppie. Un blocco non valido si
    salta: lo segnala già il campionato."""
    out: dict[str, list[str]] = {}
    for lega, f in candidate(radice).values():
        if lega != "trade":
            continue
        try:
            t = leggi_trade(f.read_text(encoding="utf-8"))
        except (ValueError, yaml.YAMLError):
            continue
        for s in filter(None, (simbolo_prezzi(t), t.get("coppia"))):
            out.setdefault(str(s), []).append(str(f.relative_to(radice)))
    return out


def serie_coppia(a: pd.Series, b: pd.Series, beta: float, dal) -> pd.Series:
    """B-084. Indice dello spread A meno beta·B a lordo 1, uguale a 100 alla chiusura di `dal`: stop e obiettivo
    di una coppia si scrivono su questo indice, così il trade si simula come un titolo solo."""
    px = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna().astype(float)
    px = px[px.index >= pd.Timestamp(dal)]
    r = (px["a"].pct_change() - beta * px["b"].pct_change()) / (1 + abs(beta))
    return 100 * (1 + r.fillna(0.0)).cumprod()


def _parametri(cartella_dati: Path, f: Path, s) -> dict:
    esame = cartella_dati / "backtest" / f"{f.stem}.json"
    if esame.is_file():
        scelte = json.loads(esame.read_text(encoding="utf-8")).get("scelte_walk_forward") or []
        if scelte:
            return scelte[-1]["parametri"]
    return s.combinazioni()[0]


def _parametri_combinata(cartella_dati: Path, f: Path, s) -> dict:
    """Parametri fissati di ogni componente (la sua ultima scelta della walk-forward) e dei pesi."""
    comp = {}
    for nome in s.componenti:
        fc = cb.risolvi(f.parent, nome)
        comp[fc.stem] = _parametri(cartella_dati, fc, bt.leggi_strategia(fc.read_text(encoding="utf-8")))
    return {"pesi": {"vol_finestra": 60, "ribilancio": 21, **s.parametri}, "componenti": comp}


def aggiorna_registro(config: Config, oggi: date) -> dict:
    percorso = config.cartella_dati / "paper" / "registro.json"
    registro = json.loads(percorso.read_text(encoding="utf-8")) if percorso.is_file() else {}
    attive = candidate(config.radice)
    for nome, (lega, f) in attive.items():
        voce = registro.get(nome)
        if voce is None or voce.get("stato") == "sospesa":
            nuova = {"file": str(f.relative_to(config.radice)), "dal": oggi.isoformat(), "stato": "attiva",
                     "lega": lega}
            if lega != "trade":
                s = bt.leggi_strategia(f.read_text(encoding="utf-8"))
                if isinstance(s, StrategiaCombinata):
                    nuova["parametri"] = _parametri_combinata(config.cartella_dati, f, s)
                else:
                    nuova["parametri"] = _parametri(config.cartella_dati, f, s)
            if voce:
                nuova["ripartita"] = True
            registro[nome] = nuova
        elif voce.get("lega") != lega:  # promossa o retrocessa: stessa storia, lega nuova
            voce.update(lega=lega, cambio_lega=oggi.isoformat())
    for nome, voce in registro.items():
        if nome not in attive and voce.get("stato") == "attiva":
            voce.update(stato="sospesa", sospesa_il=oggi.isoformat())
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(registro, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return registro


# ---------------------------------------------------------------- simulazione

def _descrivi(pesi: pd.Series) -> str:
    vivi = {k: v for k, v in pesi.items() if abs(v) > 1e-6}
    if not vivi:
        return "liquidità"
    return ", ".join(f"{'corto' if v < 0 else 'lungo'} {k} {abs(v) * 100:.0f}%" for k, v in vivi.items())


def metriche(r: pd.Series, r_confronto: pd.Series) -> dict:
    """Numeri della classifica su rendimenti giornalieri dal giorno dopo la partenza."""
    valore = CAPITALE * float((1 + r).prod()) if len(r) else CAPITALE
    conf = CAPITALE * float((1 + r_confronto.reindex(r.index).fillna(0)).prod()) if len(r) else CAPITALE
    return {"giorni": int(len(r)), "valore": round(valore, 2), "rendimento": valore / CAPITALE - 1,
            "rendimento_oggi": float(r.iloc[-1]) if len(r) else 0.0,
            "max_drawdown": bt.max_drawdown(r) if len(r) else 0.0,
            "sharpe": bt.sharpe(r) if len(r) >= SEDUTE_MINIME_SHARPE else None,
            "compra_e_tieni": conf / CAPITALE - 1, "contro_compra_e_tieni": (valore - conf) / CAPITALE,
            "curva": {str(k.date()): round(float(v), 2) for k, v in (CAPITALE * (1 + r).cumprod()).tail(90).items()}}


def simula(voce: dict, s, storici, oggi: date) -> dict:
    """Strategia: risultato dal giorno dopo `voce['dal']` (fino a `sospesa_il` se sospesa)."""
    dal = pd.Timestamp(voce["dal"])
    fine = pd.Timestamp(voce.get("sospesa_il") or oggi.isoformat())
    p = voce["parametri"]
    c = storici[storici.index <= fine]
    if isinstance(s, pf.StrategiaMulti):
        r, _, pos = pf.rendimenti_multi(c, s, p)
        cm = pf._marca(c, s)
        segnale = pf.REGOLE_MULTI[s.regola](cm, **p).reindex(columns=c.columns).iloc[-1].fillna(0)
        segnale[[x for x in c.columns if x not in pf._negoziabili(cm)]] = 0.0
        if s.direzione == "long":
            segnale = segnale.clip(lower=0)
        attuale = pos.iloc[-1] if len(pos) else segnale * 0
        trade = pf._trade_multi(pos[pos.index > dal])
        r_conf = c[pf._negoziabili(cm)].pct_change().mean(axis=1)
    else:
        r, pos = bt.rendimenti(c, s, p)
        sg = bt.segnale_regola(c, s, p)
        if s.direzione == "long":
            sg = sg.clip(lower=0)
        sg = bt.applica_uscite(sg, c, getattr(s, "stop_pct", None), getattr(s, "sedute_max", None))
        ultimo = float(sg.iloc[-1]) if len(sg) and math.isfinite(sg.iloc[-1]) else 0.0
        segnale = pd.Series({s.ticker: ultimo})
        attuale = pd.Series({s.ticker: float(pos.iloc[-1]) if len(pos) else 0.0})
        trade = bt._trade(pos[pos.index > dal])
        r_conf = c.pct_change()
    r = r[r.index > dal]
    return {**metriche(r, r_conf), "trade": trade,
            "ultimo_prezzo_del": str(c.index[-1].date()) if len(c) else None,
            "posizione_attuale": _descrivi(attuale), "prossima_seduta": _descrivi(segnale),
            "cambia": _descrivi(attuale) != _descrivi(segnale)}


def simula_combinata(voce: dict, s, cartella: Path, oggi: date, csv_dir=None) -> dict:
    """Portafoglio di strategie: ogni componente con i suoi parametri fissati; pesi a rischio pari calcolati sulla
    storia delle componenti fino al giorno prima, come nel backtest. Confronto: le componenti a pesi uguali."""
    dal = pd.Timestamp(voce["dal"])
    fine = pd.Timestamp(voce.get("sospesa_il") or oggi.isoformat())
    p = voce["parametri"]
    flussi, trade = {}, 0
    mappa = {"componenti": len(p["componenti"]), "non_comprabili_ue": [], "costo_in_piu": 0.0}
    for nome, par in p["componenti"].items():
        comp = bt.leggi_strategia(cb.risolvi(cartella, nome).read_text(encoding="utf-8"))
        c = _storici(comp, csv_dir)
        c = c[c.index <= fine]
        if isinstance(comp, pf.StrategiaMulti):
            r, _, pos = pf.rendimenti_multi(c, comp, par)
            aperture = pf._trade_multi(pos[pos.index > dal])
        else:
            r, pos = bt.rendimenti(c.dropna().astype(float), comp, par)
            aperture = bt._trade(pos[pos.index > dal])
        trade += aperture
        k = len(p["componenti"])
        cm = costo_mappa(comp, aperture, CAPITALE / k, par)
        mappa["non_comprabili_ue"] += [x for x in cm["non_comprabili_ue"] if x not in mappa["non_comprabili_ue"]]
        if cm["costo_in_piu"] is not None:
            mappa["costo_in_piu"] += cm["costo_in_piu"] / k
        r.index = pd.DatetimeIndex(r.index).normalize()
        flussi[nome] = r[r.index.day_of_week < 5]
    r = pd.DataFrame(flussi).dropna()
    w = cb.pesi(r, s.regola, p["pesi"]["vol_finestra"], p["pesi"]["ribilancio"])
    cambi = w.fillna(0).diff().abs().sum(axis=1)
    netti = ((w * r).sum(axis=1) - cambi * float(s.costi_bps) / 10_000)
    dopo = netti.index > dal
    ultimi = w.iloc[-1].fillna(0) if len(w) else pd.Series(dtype=float)
    pesi_txt = ", ".join(f"{re.sub(r'^[0-9-]+', '', k)} {v * 100:.0f}%" for k, v in ultimi.items()) or "liquidità"
    return {**metriche(netti[dopo], r.mean(axis=1)), "trade": int(trade),
            "ultimo_prezzo_del": str(r.index[-1].date()) if len(r) else None,
            "posizione_attuale": pesi_txt, "prossima_seduta": pesi_txt, "cambia": False, "costi_mappa": mappa}


def costo_mappa(s, aperture: int, capitale: float = None, parametri: dict | None = None) -> dict:
    """Costo in più della mappa (`desk/mappa_costi.py`) sull'ordine vero: `capitale` diviso le gambe della scheda."""
    capitale = CAPITALE if capitale is None else capitale
    if parametri and hasattr(s, "parametri"):
        s = copy.copy(s)
        s.parametri = {**(s.parametri or {}), **parametri}
    n, _ = costi_reali.gambe(s)
    return mappa_costi.costo_paper(s, n, int(aperture or 0), float(s.costi_bps), capitale)


def _con_costi_mappa(riga: dict) -> None:
    """Aggiunge accanto al risultato quello con i costi della mappa e il segno «non comprabile da un conto UE»;
    non riscrive il rendimento del paper."""
    cm = riga.get("costi_mappa") or {}
    riga["non_comprabile_ue"] = bool(cm.get("non_comprabili_ue"))
    if riga.get("rendimento") is not None and cm.get("costo_in_piu") is not None:
        riga["rendimento_costi_mappa"] = riga["rendimento"] - cm["costo_in_piu"]


def simula_trade(voce: dict, t: dict, c: pd.Series, oggi: date) -> dict:
    """Trade discrezionale su chiusure giornaliere: il limite scatta se la chiusura lo tocca entro `valida_giorni`
    sedute (senza limite: alla prima chiusura dopo la partenza); stop e obiettivo sulle chiusure; esce alla scadenza.
    Costi `costi_bps` in entrata e in uscita."""
    dal = pd.Timestamp(voce["dal"])
    fine = pd.Timestamp(voce.get("sospesa_il") or oggi.isoformat())
    c = c[(c.index > dal) & (c.index <= fine)].astype(float)
    segno = 1 if t["lato"] == "long" else -1
    costo = float(t["costi_bps"]) / 10_000
    scadenza = pd.Timestamp(t["scadenza"]) if t.get("scadenza") else None
    stato, prezzo_in, giorno_in, prezzo_out, giorno_out, motivo = "in attesa", None, None, None, None, ""
    r = pd.Series(0.0, index=c.index)
    prec = None
    for i, (d, px) in enumerate(c.items()):
        if stato == "in attesa":
            lim = t.get("entrata")
            tocca = lim is None or (px <= float(lim) if segno > 0 else px >= float(lim))
            if tocca:  # con il limite si entra al limite (prudente: la chiusura è pari o migliore)
                prezzo_in = float(lim) if lim is not None else px
                stato, giorno_in = "aperto", d
                r[d] = segno * (px / prezzo_in - 1) - costo
            elif i + 1 >= int(t["valida_giorni"]):
                stato, motivo = "decaduto", "il limite non è scattato in tempo"
        elif stato == "aperto":
            r[d] = segno * (px / prec - 1)
            esci = None
            if t.get("stop") is not None and (px - float(t["stop"])) * segno <= 0:
                esci = "stop"
            elif t.get("obiettivo") is not None and (px - float(t["obiettivo"])) * segno >= 0:
                esci = "obiettivo"
            elif scadenza is not None and d >= scadenza:
                esci = "scadenza"
            if esci:
                r[d] -= costo
                stato, prezzo_out, giorno_out, motivo = "chiuso", px, d, esci
        prec = px
    pos = "liquidità" if stato != "aperto" else f"{'lungo' if segno > 0 else 'corto'} {simbolo_prezzi(t)} 100%"
    return {**metriche(r, c.pct_change().fillna(0)),
            "trade": int(giorno_in is not None), "stato_trade": stato, "motivo_uscita": motivo,
            "entrata": prezzo_in, "entrata_il": str(giorno_in.date()) if giorno_in is not None else None,
            "uscita": prezzo_out, "uscita_il": str(giorno_out.date()) if giorno_out is not None else None,
            "ultimo_prezzo": float(c.iloc[-1]) if len(c) else None,
            "ultimo_prezzo_del": str(c.index[-1].date()) if len(c) else None,
            "posizione_attuale": pos, "prossima_seduta": pos, "cambia": False}


def _storici(s, csv_dir=None):
    if isinstance(s, pf.StrategiaMulti):
        return pf.carica(s, csv_dir)
    bt.carica_segnale(s, csv_dir)
    if csv_dir:
        c = bt.storico_csv(Path(csv_dir) / f"{s.ticker}.csv")
        if s.esecuzione == "apertura":
            s.aperture = bt.storico_csv(Path(csv_dir) / f"{s.ticker}.csv", nomi=("open", "apertura"))
        return c
    c = bt.storico_yahoo(s.ticker)  # pragma: no cover - rete
    if s.esecuzione == "apertura":  # pragma: no cover
        s.aperture = bt.storico_yahoo(s.ticker, "Open")
    return c


def _chiusure(ticker: str, csv_dir=None) -> pd.Series:
    return bt.storico_csv(Path(csv_dir) / f"{ticker}.csv") if csv_dir else bt.storico_yahoo(ticker)  # pragma: no cover


def _regime_corrente(config: Config, oggi: date) -> dict:
    """Fotografia del pacchetto disponibile al resoconto, senza attribuirla ai rendimenti passati."""
    try:
        pacchetto = json.loads((config.cartella_dati / "ultimo.json").read_bytes())
        regime = pacchetto["regime"]
        giorno = date.fromisoformat(regime["data"])
        limite = (config.dati.get("regime") or {}).get("eta_massima_giorni", 4)
        if (regime["disponibile"] is True and giorno <= date.fromisoformat(pacchetto["data"]) <= oggi
                and (oggi - giorno).days <= limite):
            return {"disponibile": True, "data": giorno.isoformat(), "nome": regime["nome"],
                    "gruppo": bt.GRUPPO_REGIME[regime["nome"]]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"disponibile": False}


def _favorevole_solo_in(cartella_dati: Path, nome: str, oggi: date) -> str | None:
    """Una nota sull'ultimo esame disponibile. Le strategie precedenti a B-017 possono non averla."""
    try:
        esame = json.loads((cartella_dati / "backtest" / f"{nome}.json").read_bytes())
        p = esame["per_regime"]
        gruppo = p["favorevole_solo_in"]
        if (gruppo in bt.REGIMI and date.fromisoformat(esame["data"]) <= oggi
                and (not p.get("ultimo_dato") or date.fromisoformat(p["ultimo_dato"]) <= oggi)):
            return gruppo
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def esegui(config: Config, oggi: date | None = None, csv_dir=None, leghe: tuple[str, ...] | None = None) -> dict:
    """Tutte le leghe in `dati/paper/ultimo.*`. Con `leghe` solo quelle, in `dati/paper/<lega>.*` (B-124: dal
    container si rifà la lega «trade» senza toccare il campionato copiato dal repo pubblico)."""
    oggi = oggi or date.today()
    registro = aggiorna_registro(config, oggi)
    concorrenti = []
    for nome, voce in sorted(registro.items()):
        if leghe and voce.get("lega", "promosse") not in leghe:
            continue
        inizio = time.monotonic()
        bt.STIMATE_CORRENTI.clear()
        riga = {"nome": nome, "lega": voce.get("lega", "promosse"),
                **{k: voce.get(k) for k in ("file", "dal", "parametri", "stato", "sospesa_il")}}
        if riga["lega"] != "trade":
            riga["favorevole_solo_in"] = _favorevole_solo_in(config.cartella_dati, nome, oggi)
            riga["non_aggiunge_nucleo"] = contributo_nucleo.etichetta_di(config.cartella_dati, nome)
        try:
            contenuto = (config.radice / voce["file"]).read_text(encoding="utf-8")
            if riga["lega"] == "trade":
                t = leggi_trade(contenuto)
                if t.get("coppia"):
                    c = serie_coppia(_chiusure(t["ticker"], csv_dir), _chiusure(t["coppia"], csv_dir), float(t["beta"]),
                                     voce["dal"])
                    riga.update(ticker=f"{t['ticker']}/{t['coppia']}", regola=f"coppia {t['lato']}",
                                esecuzione="chiusura", piano=t)
                else:
                    c = _chiusure(simbolo_prezzi(t), csv_dir)
                    riga.update(ticker=simbolo_prezzi(t), regola=f"trade {t['lato']}", esecuzione="chiusura", piano=t)
                riga.update(simula_trade(voce, t, c, oggi))
            elif isinstance(s := bt.leggi_strategia(contenuto), StrategiaCombinata):
                riga.update(ticker=s.ticker, regola=f"portafoglio {s.regola}", esecuzione="chiusura")
                riga.update(simula_combinata(voce, s, (config.radice / voce["file"]).parent, oggi, csv_dir))
            else:
                riga.update(ticker=s.ticker, regola=s.regola, esecuzione=getattr(s, "esecuzione", "chiusura"))
                riga.update(simula(voce, s, _storici(s, csv_dir), oggi))
                riga["costi_mappa"] = costo_mappa(s, riga.get("trade"), parametri=voce.get("parametri"))
            if riga["lega"] != "trade":
                _con_costi_mappa(riga)
        except Exception as e:  # un concorrente rotto non ferma gli altri
            riga["errore"] = f"{type(e).__name__}: {e}"
        if bt.STIMATE_CORRENTI:
            riga["chiusure_stimate"] = dict(bt.STIMATE_CORRENTI)
        print(f"{nome}: {time.monotonic() - inizio:.0f} s" + (f" ({riga['errore'][:80]})" if riga.get("errore") else ""),
              file=sys.stderr, flush=True)  # nel log del workflow: chi rallenta il giro
        concorrenti.append(riga)
    concorrenti.sort(key=lambda x: (list(LEGHE).index(x["lega"]) if x["lega"] in LEGHE else 9,
                                    x.get("stato") != "attiva", -(x.get("rendimento") or 0)))
    esito = {"data": oggi.isoformat(), "capitale_per_strategia": CAPITALE, "leghe": LEGHE,
             "regime": _regime_corrente(config, oggi),
             "nota": "Soldi virtuali, nessun ordine. Rendimenti nella valuta dello strumento, cambio escluso.",
             "chiusure_stimate": dict(bt.STIMATE_TUTTE),
             "strategie": concorrenti}
    cartella = config.cartella_dati / "paper"
    cartella.mkdir(parents=True, exist_ok=True)
    nome_file = "_".join(leghe) if leghe else "ultimo"
    (cartella / f"{nome_file}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1, default=str),
                                                encoding="utf-8")
    (cartella / f"{nome_file}.md").write_text(testo(esito), encoding="utf-8")
    return esito


# ---------------------------------------------------------------- uscite

def _f(x, perc=False):
    return bt._f(x, perc) if x is not None else "n.d."


def _segno(x):
    return ("+" if x is not None and x > 0 else "") + _f(x, True)


def _nota_regime(esito: dict) -> str:
    r = esito.get("regime") or {}
    if not r.get("disponibile"):
        return "Regime del cockpit non disponibile alla data del resoconto."
    return f"Regime al resoconto **{r['gruppo']}** ({r['nome']}, cockpit del {r['data']})."


def _nota_strategia(x: dict, breve: bool = False) -> str:
    """`breve`: nelle tabelle del campionato l'etichetta del nucleo è un segno (†) spiegato una volta sotto le
    tabelle; il 22/12 la frase intera compariva 41 volte nel resoconto e allungava il brief."""
    gruppo = x.get("favorevole_solo_in")
    nota = f" (Sharpe del backtest favorevole solo in {gruppo})" if gruppo else ""
    if x.get("non_aggiunge_nucleo"):
        nota = (" †" + nota) if breve else nota + f" (*{x['non_aggiunge_nucleo']}*)"
    stimate = sorted({d for v in (x.get("chiusure_stimate") or {}).values() for d in v})
    if stimate:
        nota += f" (chiusura stimata dalla barra oraria: {', '.join(stimate)})"
    return nota


SEGNO_UE, NON_COMPRABILE = "⛔", "non comprabile da un conto UE"


def _segno_ue(x: dict) -> str:
    if not x.get("non_comprabile_ue"):
        return ""
    simboli = (x.get("costi_mappa") or {}).get("non_comprabili_ue") or []
    stato = "" if simboli == ["TQQQ"] else ", solo misura"
    return f" {SEGNO_UE} *{NON_COMPRABILE}*{stato} ({mappa_costi.motivo_ue(simboli)})"


def _colonna_mappa(x: dict) -> str:
    if x.get("rendimento_costi_mappa") is None:
        return "n.d."
    return _segno(x["rendimento_costi_mappa"])


def testo(esito: dict) -> str:
    righe = [f"## Campionato di paper trading ({esito['data']})", "",
             _nota_regime(esito), "",
             "1.000 € virtuali per concorrente dal giorno dopo l'iscrizione; nessun ordine vero. Sharpe dopo "
             f"{SEDUTE_MINIME_SHARPE} sedute. «Contro C&T» = differenza dal compra e tieni degli stessi strumenti.", ""]
    if not esito["strategie"]:
        return "\n".join(righe + ["Nessun concorrente in gara.", ""])
    cambi = [x for x in esito["strategie"] if x.get("cambia") and x.get("stato") == "attiva"]
    if cambi:
        righe += ["**Cambiano posizione alla prossima seduta:** " + "; ".join(
            f"{x['nome']} → {x['prossima_seduta']}" for x in cambi) + ".", ""]
    for lega, titolo in esito.get("leghe", LEGHE).items():
        gruppo = [x for x in esito["strategie"] if x.get("lega") == lega]
        if not gruppo:
            continue
        righe += [f"### {titolo}", "",
                  "| # | Concorrente | Oggi | Da inizio | Con i costi della mappa | Contro C&T | Drawdown | Sharpe | Posizione |",
                  "|---:|---|---:|---:|---:|---:|---:|---:|---|"]
        for i, x in enumerate(gruppo, 1):
            if x.get("errore"):
                righe.append(f"| {i} | {x['nome']} | errore: {x['errore'][:60]} | | | | | | |")
                continue
            nota = "" if x.get("stato") == "attiva" else " (sospesa)"
            if x.get("stato_trade"):
                nota += f" ({x['stato_trade']}{', ' + x['motivo_uscita'] if x.get('motivo_uscita') else ''})"
            righe.append(f"| {i} | {x['nome']}{nota}{_nota_strategia(x, breve=True)}{_segno_ue(x)} | "
                         f"{_segno(x.get('rendimento_oggi'))} | {_segno(x.get('rendimento'))} | {_colonna_mappa(x)} | "
                         f"{_segno(x.get('contro_compra_e_tieni'))} | "
                         f"{_f(x.get('max_drawdown'), True)} | {_f(x.get('sharpe'))} | {x.get('posizione_attuale')} |")
        righe.append("")
    if any(x.get("rendimento_costi_mappa") is not None for x in esito["strategie"]):
        righe += ["«Con i costi della mappa»: lo stesso risultato se ogni apertura pagasse l'andata e ritorno di "
                  "`desk/mappa_costi.py` sull'ordine vero (1.000 € diviso le posizioni tenute insieme, ETF USA nel loro "
                  "equivalente UCITS), uscita compresa; il paper resta ai costi della scheda.", ""]
    if any(x.get("non_comprabile_ue") for x in esito["strategie"]):
        righe += [f"{SEGNO_UE} **{NON_COMPRABILE}**: compra strumenti che un conto UE non può comprare (ETF USA a "
                  "leva o sulla volatilità, indici CBOE che si replicano solo con opzioni). Resta in gara come "
                  "confronto, non è replicabile così com'è. «Solo misura»: nessun equivalente comprabile che segua "
                  "l'originale (verifica del 24/12); dove c'è, la versione comprabile è in gara accanto.", ""]
    if any(x.get("non_aggiunge_nucleo") for x in esito["strategie"]):
        righe += [f"† *{contributo_nucleo.ETICHETTA.capitalize()}*: con il 20% del conto non rende più del nucleo 70/30 e "
                  "non toglie più drawdown dei Treasury (regola del 22/12). Resta in paper, ma non si propone per il conto "
                  "vero.", ""]
    return "\n".join(righe)


def in_pagella(pagella: Path, esito: dict) -> None:
    """Aggiunge (o sostituisce) la sezione del campionato nella pagella del sabato, senza tabelle (la pagina del
    cruscotto legge le tabelle della pagella come schede delle tesi)."""
    t = pagella.read_text(encoding="utf-8") if pagella.is_file() else ""
    t = re.sub(r"\n?## (Paper trading|Campionato di paper trading) \(.*?(?=\n## |\Z)", "", t, flags=re.S).rstrip()
    righe = [f"## Campionato di paper trading ({esito['data']})", "", _nota_regime(esito), ""]
    for lega, titolo in esito.get("leghe", LEGHE).items():
        for x in [x for x in esito["strategie"] if x.get("lega") == lega and not x.get("errore")]:
            righe.append(f"- {titolo} · **{x['nome']}**: {_segno(x.get('rendimento'))} da inizio "
                         f"({x.get('giorni')} sedute), contro compra e tieni {_segno(x.get('contro_compra_e_tieni'))}, "
                         f"drawdown {_f(x.get('max_drawdown'), True)}, Sharpe {_f(x.get('sharpe'))}"
                         f"{_nota_strategia(x)}.")
    pagella.write_text((t + "\n\n" if t else "") + "\n".join(righe) + "\n", encoding="utf-8")
