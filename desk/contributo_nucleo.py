"""Contributo al nucleo dopo le tasse (CEO 22/12): una strategia nuova si promuove solo se aggiunge qualcosa al
nucleo del conto (70% S&P 500, 30% Treasury 7-10 anni, in euro), in rendimento dopo le tasse o in drawdown.

La regola è in `config/contributo_nucleo.yaml`, scritta prima di guardare i risultati. La prova mette il 20% del
conto nella strategia (la sua curva fuori campione settimanale, in euro) e l'80% nel nucleo, e la confronta sullo
stesso periodo con il nucleo pieno e con il nucleo difeso (80% nucleo e 20% Treasury in più). I prezzi del nucleo sono
quelli giornalieri di SPY, IEF ed EUR/USD (`dati/backtest/nucleo_giornaliero.csv`, workflow pubblico «controllo»,
modo nucleo)."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pandas as pd
import yaml

REGOLA_FILE = Path("config") / "contributo_nucleo.yaml"
CSV_NUCLEO = Path("backtest") / "nucleo_giornaliero.csv"
SUFFISSI_EURO = (".DE", ".PA", ".MI", ".AS", ".MC", ".BR", ".F", "-EUR")
PREDEFINITA = {"dal": "2026-12-22", "quota": 0.20, "anni_minimi": 5, "resa_min_punti": 0.30,
               "dd_tolleranza_punti": 1.0, "dd_min_punti": 1.0, "resa_tolleranza_punti": 0.10,
               "pesi_nucleo": {"azioni": 0.70, "treasury": 0.30},
               "aliquote": {"azioni": 0.26, "treasury": 0.125, "strategia": 0.26}, "ivafe": 0.002}


def regola(radice: Path) -> dict:
    f = radice / REGOLA_FILE
    r = dict(PREDEFINITA)
    if f.exists():
        r.update(yaml.safe_load(f.read_text(encoding="utf-8")) or {})
    r["dal"] = str(r["dal"])
    return r


def nucleo_settimanale(csv: Path) -> pd.DataFrame:
    """Indici settimanali (venerdì) in euro delle due gambe del nucleo e cambio EUR/USD (dollari per un euro)."""
    d = pd.read_csv(csv, parse_dates=["data"]).set_index("data").sort_index().dropna()
    out = pd.DataFrame({"azioni": d["s"] / d["fx"], "treasury": d["i"] / d["fx"], "fx": d["fx"]})
    w = out.resample("W-FRI").last().dropna()
    w.attrs["ultimo"] = str(d.index[-1].date())
    return w


def in_euro(esito: dict) -> bool:
    simboli = esito.get("universo") or [esito.get("ticker")]
    simboli = [str(x) for x in simboli if x and ":" not in str(x) and not str(x).startswith("^")]
    return bool(simboli) and all(x.upper().endswith(SUFFISSI_EURO) for x in simboli)


def curva_strategia(esito: dict, fx: pd.Series) -> pd.Series | None:
    c = esito.get("curva_fuori_campione") or {}
    if not c.get("date"):
        return None
    s = pd.Series(c["strategia"], index=pd.to_datetime(c["date"]), dtype=float)
    s = s[~s.index.duplicated(keep="last")]
    if in_euro(esito):
        return s
    return (s / fx.reindex(s.index, method="ffill")).dropna()


def simula(gambe: pd.DataFrame, pesi: dict, aliquote: dict, annuale: set[str], ivafe: float = 0.0) -> dict:
    """Valore settimanale di 1 € con ribilancio alla prima settimana di ogni anno e tasse italiane.
    Le gambe in `annuale` (la strategia, che compra e vende di continuo) pagano ogni anno sul guadagno dell'anno;
    le altre pagano al ribilancio sulla parte venduta e alla fine sul guadagno non realizzato. Perdite perse."""
    nomi = [k for k in pesi if pesi[k] > 0]
    g = gambe[nomi].dropna()
    val = {k: pesi[k] for k in nomi}
    base = dict(val)
    anno, serie, date_ = g.index[0].year, [], []
    prec = g.iloc[0]
    for t, riga in g.iterrows():
        for k in nomi:
            val[k] *= riga[k] / prec[k]
        prec = riga
        if t.year != anno:
            anno = t.year
            tasse = 0.0
            for k in nomi:
                if k in annuale:
                    tasse += max(val[k] - base[k], 0.0) * aliquote[k]
            tot = sum(val.values()) - tasse
            tot -= tot * ivafe  # IVAFE dell'anno sul valore al 31/12 (conto titoli estero)
            for k in nomi:
                nuovo = tot * pesi[k]
                if k not in annuale and val[k] > nuovo and val[k] > 0:
                    venduto = val[k] - nuovo
                    gain = max(1 - base[k] / val[k], 0.0) * venduto
                    tasse_k = gain * aliquote[k]
                    base[k] *= nuovo / val[k]
                    tot -= tasse_k
                elif k not in annuale:
                    base[k] += nuovo - val[k]
            for k in nomi:
                nuovo = tot * pesi[k]
                if k in annuale:
                    base[k] = nuovo
                val[k] = nuovo
        serie.append(sum(val.values()))
        date_.append(t)
    v = pd.Series(serie, index=date_)
    finale = sum(max(val[k] - base[k], 0.0) * aliquote[k] for k in nomi)
    anni = (v.index[-1] - v.index[0]).days / 365.25
    netto = v.iloc[-1] - finale
    mesi = v.resample("ME").last()
    mensili = mesi / mesi.shift(1).fillna(1.0) - 1
    return {"resa_dopo_tasse_pct": round(100 * (netto ** (1 / anni) - 1), 2) if anni > 0 else None,
            "dd_pct": round(100 * float((v / v.cummax() - 1).min()), 1),
            "mese_peggiore_pct": round(100 * float(mensili.min()), 1)}


def misura(esito: dict, nucleo: pd.DataFrame, r: dict) -> dict:
    s = curva_strategia(esito, nucleo["fx"])
    if s is None or s.empty:
        return {"esito": "n.d.", "motivo": "manca la curva fuori campione"}
    g = nucleo[["azioni", "treasury"]].join(s.rename("strategia"), how="inner").dropna()
    anni = (g.index[-1] - g.index[0]).days / 365.25 if len(g) > 1 else 0
    if anni < r["anni_minimi"]:
        return {"esito": "n.d.", "motivo": f"solo {anni:.1f} anni in comune con il nucleo (servono {r['anni_minimi']})"
                .replace(".", ",", 1)}
    q, pn, al = float(r["quota"]), r["pesi_nucleo"], r["aliquote"]
    a, t = float(pn["azioni"]), float(pn["treasury"])
    iv = float(r.get("ivafe", 0.0))
    pieno = simula(g, {"azioni": a, "treasury": t}, al, set(), iv)
    difeso = simula(g, {"azioni": a * (1 - q), "treasury": t * (1 - q) + q}, al, set(), iv)
    mix = simula(g, {"azioni": a * (1 - q), "treasury": t * (1 - q), "strategia": q}, al, {"strategia"}, iv)
    resa = mix["resa_dopo_tasse_pct"] - pieno["resa_dopo_tasse_pct"]
    via_a = resa >= r["resa_min_punti"] and mix["dd_pct"] >= pieno["dd_pct"] - r["dd_tolleranza_punti"]
    via_b = (mix["dd_pct"] >= difeso["dd_pct"] + r["dd_min_punti"]
             and mix["resa_dopo_tasse_pct"] >= difeso["resa_dopo_tasse_pct"] - r["resa_tolleranza_punti"])
    if via_a:
        motivo = f"rende {_p(resa)} punti in più del nucleo dopo le tasse"
    elif via_b:
        motivo = (f"toglie più drawdown dei Treasury ({_p(mix['dd_pct'])}% contro {_p(difeso['dd_pct'])}%) "
                  "senza rendere meno")
    else:
        motivo = (f"dopo le tasse {_p(resa)} punti contro il nucleo, drawdown {_p(mix['dd_pct'])}% contro "
                  f"{_p(pieno['dd_pct'])}% (nucleo) e {_p(difeso['dd_pct'])}% (nucleo con più Treasury)")
    return {"esito": "aggiunge" if via_a or via_b else "non aggiunge", "motivo": motivo,
            "dal": str(g.index[0].date()), "al": min(str(g.index[-1].date()), nucleo.attrs.get("ultimo", "9999")),
            "quota": q,
            "valuta": "euro" if in_euro(esito) else "dollari, convertiti in euro",
            "nucleo": pieno, "nucleo_difeso": difeso, "con_strategia": mix,
            "differenza_resa_punti": round(resa, 2)}


def _p(x: float) -> str:
    return (f"{x:+.1f}" if isinstance(x, float) and abs(x) < 100 else str(x)).replace(".", ",")


def data_scheda(percorso: Path) -> str | None:
    m = re.match(r"(\d{4}-\d{2}-\d{2})", Path(percorso).stem)
    return m.group(1) if m else None


def applica(esito: dict, percorso: Path, radice: Path, cartella_dati: Path) -> dict:
    """Aggiunge `contributo_nucleo` all'esito del backtest. Per le schede datate dal giorno della regola in poi una
    PROMOSSA che non aggiunge al nucleo (o che non si può misurare) diventa DA RIVEDERE."""
    if "fuori_campione" not in esito or esito.get("direzione") == "short":
        return esito
    r = regola(radice)
    csv = cartella_dati / CSV_NUCLEO
    c = misura(esito, nucleo_settimanale(csv), r) if csv.exists() else {
        "esito": "n.d.", "motivo": f"manca {CSV_NUCLEO.as_posix()} (workflow controllo, modo nucleo)"}
    nuova = (data_scheda(percorso) or "") >= r["dal"]
    c["vincolante"] = nuova
    esito = {**esito, "contributo_nucleo": c}
    if nuova and esito.get("verdetto") == "PROMOSSA" and c["esito"] != "aggiunge":
        esito["verdetto"] = "DA RIVEDERE"
        esito["motivo"] = (f"supera le soglie del motore, ma {'non aggiunge al nucleo' if c['esito'] == 'non aggiunge' else 'il contributo al nucleo non si misura'}: "
                           f"{c['motivo']}")
    return esito


def riga(c: dict) -> str:
    if not c:
        return ""
    if c["esito"] == "n.d.":
        return f"**Contributo al nucleo: non misurato** ({c['motivo']})."
    n, d, m = c["nucleo"], c["nucleo_difeso"], c["con_strategia"]
    quota = f"{c['quota'] * 100:.0f}%"
    return "\n".join([
        f"**Contributo al nucleo: {c['esito']}** · {c['motivo']}.", "",
        f"| {c['dal']} → {c['al']}, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + {quota} Treasury | "
        f"Nucleo + {quota} strategia |", "|---|---:|---:|---:|",
        f"| Rendimento annuo dopo le tasse | {_n(n['resa_dopo_tasse_pct'])}% | {_n(d['resa_dopo_tasse_pct'])}% | "
        f"{_n(m['resa_dopo_tasse_pct'])}% |",
        f"| Drawdown (settimanale) | {_n(n['dd_pct'])}% | {_n(d['dd_pct'])}% | {_n(m['dd_pct'])}% |",
        f"| Mese peggiore | {_n(n['mese_peggiore_pct'])}% | {_n(d['mese_peggiore_pct'])}% | "
        f"{_n(m['mese_peggiore_pct'])}% |", "",
        "Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: " + (
            "vincola la promozione." if c.get("vincolante") else "per le schede prima del 22/12 è solo informativa.")
        + f" Strategia in {c['valuta']}."])


def _n(x) -> str:
    return "n.d." if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.1f}".replace(".", ",")


def rileggi(cartella_backtest: Path, radice: Path, cartella_dati: Path, solo: list[str] | None = None) -> list[dict]:
    """Misura il contributo di tutti gli esiti salvati in `dati/backtest/*.json` (o solo di quelli in `solo`)."""
    r = regola(radice)
    csv = cartella_dati / CSV_NUCLEO
    nucleo = nucleo_settimanale(csv)
    fuori = []
    for f in sorted(cartella_backtest.glob("*.json")):
        if solo and f.stem not in solo:
            continue
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if not isinstance(e, dict) or "fuori_campione" not in e or e.get("direzione") == "short":
            continue
        fuori.append({"scheda": f.stem, "verdetto": e.get("verdetto"), **misura(e, nucleo, r)})
    return fuori


ETICHETTA = "non aggiunge al nucleo dopo le tasse"


def etichetta(esito: dict | None) -> str | None:
    """CEO 22/12: le promosse già in gara restano in paper, ma dove è vero portano questa etichetta e non si propongono
    per il conto vero."""
    c = (esito or {}).get("contributo_nucleo") or {}
    return ETICHETTA if c.get("esito") == "non aggiunge" else None


def etichetta_di(cartella_dati: Path, nome: str) -> str | None:
    try:
        return etichetta(json.loads((cartella_dati / "backtest" / f"{nome}.json").read_bytes()))
    except (OSError, ValueError):
        return None


def scrivi(cartella_backtest: Path, radice: Path, cartella_dati: Path) -> int:
    """Scrive `contributo_nucleo` negli esiti salvati, senza toccare il verdetto (per le schede vecchie è
    un'informazione; per le nuove lo scrive già `desk backtest`). Restituisce quanti file ha aggiornato."""
    r = regola(radice)
    nucleo = nucleo_settimanale(cartella_dati / CSV_NUCLEO)
    n = 0
    for f in sorted(cartella_backtest.glob("*.json")):
        try:
            e = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if not isinstance(e, dict) or "fuori_campione" not in e or e.get("direzione") == "short":
            continue
        c = {**misura(e, nucleo, r), "vincolante": False}
        if e.get("contributo_nucleo", {}).get("vincolante"):
            continue  # già scritto dal backtest con la regola vincolante
        e["contributo_nucleo"] = c
        f.write_text(json.dumps(e, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        n += 1
    return n


def tabella(righe: list[dict]) -> str:
    out = ["| Scheda | Verdetto del motore | Contributo | Resa dopo tasse (punti) | DD con | DD nucleo | DD difeso |",
           "|---|---|---|---:|---:|---:|---:|"]
    for x in righe:
        if x["esito"] == "n.d.":
            out.append(f"| {x['scheda']} | {x['verdetto']} | n.d. ({x['motivo']}) | | | | |")
            continue
        out.append(f"| {x['scheda']} | {x['verdetto']} | {x['esito']} | {_p(x['differenza_resa_punti'])} | "
                   f"{_n(x['con_strategia']['dd_pct'])}% | {_n(x['nucleo']['dd_pct'])}% | "
                   f"{_n(x['nucleo_difeso']['dd_pct'])}% |")
    return "\n".join(out) + "\n"

