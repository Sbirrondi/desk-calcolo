"""Agente macro, parte in Python: l'apertura macro del brief e della scheda Macro del cruscotto.

Mette insieme in un solo quadro, con fonte e data per ogni numero:

- **tassi ufficiali e di mercato**: forchetta dei Fed funds (FRED), tasso BCE sui depositi ed €STR (BCE Data
  Portal), Treasury 2 e 10 anni (dal file di `desk macro`), curva euro AAA a 2, 10 e 30 anni (BCE) e il
  differenziale a 10 anni USA meno euro;
- **curva**: inclinazione 10-2 anni negli USA (FRED) e nell'area euro (BCE), con la variazione a 20 giorni;
- **cambi**: euro contro dollaro, franco, yen e sterlina (cambi di riferimento BCE) e dollaro ampio pesato (FRED);
- **banche centrali**: le prossime decisioni di Fed, BCE, Banca d'Inghilterra e Banca del Giappone dal calendario
  ufficiale in `config/banche_centrali.yaml`, con l'esito più probabile secondo Polymarket (dai sensori alternativi);
- **mappa**: crescita, inflazione attesa, condizioni finanziarie e dollaro, ognuno con direzione e motivo, da regole
  scritte qui; le probabilità che cambino le aggiunge l'agente macro (Claude), mai il codice;
- **da guardare**: i dati ad alto impatto dei prossimi giorni dal calendario archiviato da `desk calendario`.

Esce in `dati/macro/apertura.json` e `dati/macro/apertura.md`. Solo dati gratuiti; la rete è in `scarica_bce` e
nel riuso di `macro_sensori.scarica_fred`. Va lanciato dopo `desk macro`, `desk alternativi` e `desk calendario`.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import yaml

from . import macro_sensori as ms
from .config import Config

BCE_API = "https://data-api.ecb.europa.eu/service/data/{flusso}/{chiave}?startPeriod={inizio}&format=csvdata"

# codice -> (flusso, chiave, nome)
SERIE_BCE: dict[str, tuple[str, str, str]] = {
    "EUR_2A": ("YC", "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y", "Curva euro AAA 2 anni (%)"),
    "EUR_10A": ("YC", "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y", "Curva euro AAA 10 anni (%)"),
    "EUR_30A": ("YC", "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_30Y", "Curva euro AAA 30 anni (%)"),
    "BCE_DFR": ("FM", "D.U2.EUR.4F.KR.DFR.LEV", "BCE, tasso sui depositi (%)"),
    "ESTR": ("EST", "B.EU000A2X2A25.WT", "€STR (%)"),
    "EURUSD": ("EXR", "D.USD.EUR.SP00.A", "Euro/dollaro"),
    "EURCHF": ("EXR", "D.CHF.EUR.SP00.A", "Euro/franco"),
    "EURJPY": ("EXR", "D.JPY.EUR.SP00.A", "Euro/yen"),
    "EURGBP": ("EXR", "D.GBP.EUR.SP00.A", "Euro/sterlina"),
}
SERIE_FRED = {"DFEDTARL": "Fed funds, limite basso (%)", "DFEDTARU": "Fed funds, limite alto (%)"}
CAMBI = ("EURUSD", "EURCHF", "EURJPY", "EURGBP")

PAROLE_BANCA = {
    "fed": r"\bfed\b|federal reserve|\bfomc\b",
    "bce": r"\becb\b|european central bank",
    "boe": r"bank of england|\bboe\b",
    "boj": r"bank of japan|\bboj\b",
}
MESI_EN = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december")
# Voci del calendario che sono già nella riga delle banche centrali (decisione, comunicato, conferenza).
BANCHE_IN_AGENDA = re.compile(r"rate decision|refinancing rate|deposit facility|federal funds|official bank rate|"
                              r"policy rate|monetary policy|press conference|fomc|boj |boe |ecb ", re.I)
GIORNI_IT = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")

PREDEFINITI: dict[str, Any] = {
    "giorni_storia": 60,          # storia scaricata per le variazioni a 5 e 20 giorni
    "giorni_riunioni": 14,        # riunioni «vicine» nell'apertura
    "giorni_agenda": 3,           # dati ad alto impatto nei prossimi giorni
    "valute_agenda": ["USD", "EUR"],
    "soglia_breakeven_20g": 0.1,  # pp: inflazione attesa a 5 anni in salita o in calo
    "soglia_dollaro_20g_pct": 1.0,
    "soglia_curva_20g": 0.15,     # pp: curva che si irripidisce o si appiattisce
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("agente_macro") or {})}


# ---------------------------------------------------------------- serie e variazioni

def leggi_csv_bce(testo: str) -> dict[date, float]:
    """CSV del BCE Data Portal (`format=csvdata`): colonne TIME_PERIOD e OBS_VALUE, valori vuoti saltati."""
    serie = {}
    for r in csv.DictReader(io.StringIO(testo)):
        try:
            serie[date.fromisoformat((r.get("TIME_PERIOD") or "")[:10])] = float(r.get("OBS_VALUE") or "")
        except ValueError:
            continue
    return serie


def punto(serie: dict[date, float], nome: str, fonte: str, pct: bool = False) -> dict | None:
    """Ultimo valore con data e variazioni a 5 e 20 giorni (in punti, o in % se `pct`)."""
    u = ms._ultimo(serie)
    if not u:
        return None

    def var(giorni):
        prima = ms._ultimo(serie, u[0] - timedelta(days=giorni))
        if not prima:
            return None
        return round(100 * (u[1] / prima[1] - 1), 2) if pct else round(u[1] - prima[1], 3)
    return {"nome": nome, "fonte": fonte, "data": u[0].isoformat(), "valore": round(u[1], 4),
            "var_5g": var(7), "var_20g": var(28), "unita": "%" if pct else "pp"}


def differenza(a: dict | None, b: dict | None, nome: str) -> dict | None:
    """a - b su valore e variazioni (stessa unità); la data è la più vecchia delle due."""
    if not a or not b:
        return None

    def d(campo):
        return None if a.get(campo) is None or b.get(campo) is None else round(a[campo] - b[campo], 3)
    fonte = a["fonte"] if a["fonte"] == b["fonte"] else f"{a['fonte']} e {b['fonte']}"
    return {"nome": nome, "fonte": fonte, "data": min(a["data"], b["data"]),
            "valore": d("valore"), "var_5g": d("var_5g"), "var_20g": d("var_20g"), "unita": "pp"}


def da_quadro(q: dict, codice: str) -> dict | None:
    """Una serie già scaricata da `desk macro` (dati/macro/AAAA-MM-GG.json), nel formato di `punto`."""
    x = q.get(codice)
    if not isinstance(x, dict) or x.get("valore") is None:
        return None
    return {"nome": x.get("nome"), "fonte": x.get("fonte") or "FRED", "data": x.get("data"), "valore": x.get("valore"),
            "var_5g": x.get("var_5g"), "var_20g": x.get("var_20g"), "unita": "pp"}


# ---------------------------------------------------------------- banche centrali

def carica_calendario(radice: Path) -> dict[str, dict]:
    f = radice / "config" / "banche_centrali.yaml"
    if not f.is_file():
        return {}
    banche = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("banche") or {}
    uscita = {}
    for chiave, b in banche.items():
        date_ = sorted({d if isinstance(d, date) else date.fromisoformat(str(d))
                        for d in [*(b.get("storiche") or []), *(b.get("date") or [])]})
        note = {str(k): v for k, v in (b.get("note") or {}).items()}
        uscita[chiave] = {"nome": b.get("nome", chiave), "ora": str(b.get("ora", "")), "fonte": b.get("fonte"),
                          "date": date_, "note": note}
    return uscita


SOGLIA_QUOTE_COMPLETE = 0.5  # sotto, l'esito «più probabile» non è credibile: mancano mercati (B-044)


def esito_mercato(domanda: str) -> str | None:
    """«Will the ECB announce a 25 bps increase…» -> «rialzo 25 pb»; «no change» -> «tassi fermi»."""
    t = domanda.lower()
    if "no change" in t or "unchanged" in t or "pause" in t:
        return "tassi fermi"
    m = re.search(r"(\d+)\s*\+?\s*(?:bps|bp|basis)", t)
    pb = f" {m.group(1)}{'+' if '+' in m.group(0) else ''} pb" if m else ""
    if re.search(r"increase|hike|raise", t):
        return "rialzo" + pb
    if re.search(r"decrease|cut|lower", t):
        return "taglio" + pb
    return None


def unisci_mercati(*liste: Iterable[dict]) -> list[dict]:
    """Unisce più liste di mercati Polymarket senza doppioni (per slug); a parità vince la prima lista (B-044)."""
    visti, uscita = set(), []
    for lista in liste:
        for m in lista or []:
            chiave = m.get("slug") or m.get("domanda")
            if chiave in visti:
                continue
            visti.add(chiave)
            uscita.append(m)
    return uscita


def mercati_riunione(banca: str, giorno: date, mercati: Iterable[dict]) -> list[dict]:
    """Mercati Polymarket sulla decisione di quel mese: titolo con la banca e il mese (e l'anno, se c'è)."""
    pat, mese = re.compile(PAROLE_BANCA[banca]), MESI_EN[giorno.month - 1]
    visti, uscita = set(), []
    for m in mercati:
        testo = f"{m.get('evento', '')} {m.get('domanda', '')}".lower()
        if not pat.search(testo) or mese not in testo or m.get("slug") in visti or m.get("prob_si") is None:
            continue
        anni = set(re.findall(r"\b20\d\d\b", testo))
        if anni and str(giorno.year) not in anni:
            continue
        esito = esito_mercato(m.get("domanda", ""))
        if not esito:
            continue
        visti.add(m.get("slug"))
        uscita.append({"esito": esito, "prob": round(float(m["prob_si"]), 3), "var_1g": m.get("var_1g"),
                       "domanda": m.get("domanda"), "volume_24h": m.get("volume_24h")})
    return sorted(uscita, key=lambda x: -x["prob"])


def prossime_riunioni(calendario: dict[str, dict], oggi: date, mercati: list[dict]) -> list[dict]:
    """La prossima decisione di ogni banca (oggi compreso), in ordine di data, con le quote di Polymarket."""
    uscita = []
    for chiave, b in calendario.items():
        d = next((x for x in b["date"] if x >= oggi), None)
        if not d:
            continue
        quote = mercati_riunione(chiave, d, mercati)
        uscita.append({"banca": chiave, "nome": b["nome"], "giorno": d.isoformat(), "ora": b["ora"],
                       "tra_giorni": (d - oggi).days, "fonte": b["fonte"], "nota": b["note"].get(d.isoformat()),
                       "piu_probabile": quote[0] if quote else None, "quote": quote[:4]})
    return sorted(uscita, key=lambda x: (x["giorno"], x["nome"]))


# ---------------------------------------------------------------- mappa

def mappa(fred: dict, cambi: dict, p: dict) -> list[dict]:
    """Direzione di crescita, inflazione attesa, condizioni finanziarie e dollaro, con il motivo. Regole fisse."""
    q, so, sem = fred.get("quadro") or {}, fred.get("sorprese") or {}, fred.get("semaforo") or {}
    righe = []
    if so.get("n"):
        i = so.get("indice", 0)
        righe.append({"tema": "crescita", "direzione": "in miglioramento" if i > 0 else "in peggioramento" if i < 0
                      else "stabile", "motivo": f"sorprese dei dati USA {i:+d} su {so['n']} (ultimi 45 giorni)"})
    curva = (q.get("T10Y3M") or {}).get("var_20g")
    if not so.get("n") and curva is not None:
        righe.append({"tema": "crescita", "direzione": "da leggere", "motivo":
                      f"nessuna sorpresa archiviata; curva 10 anni-3 mesi {ms._segno(curva)} pp in 20 giorni"})
    be = q.get("T5YIE") or {}
    if be.get("var_20g") is not None:
        d = be["var_20g"]
        righe.append({"tema": "inflazione attesa", "direzione": "in salita" if d >= p["soglia_breakeven_20g"] else
                      "in calo" if d <= -p["soglia_breakeven_20g"] else "stabile",
                      "motivo": f"breakeven 5 anni {_num(be['valore'])}% ({ms._segno(d)} pp in 20 giorni)"})
    if sem.get("stato"):
        motivi = "; ".join(sem.get("motivi") or []) or "nessun punto oltre le soglie"
        righe.append({"tema": "condizioni finanziarie", "direzione": {"distensione": "larghe", "tensione": "strette"}
                      .get(sem["stato"], "neutre"), "motivo": f"semaforo {sem['stato']}: {motivi}"})
    dol, eur = q.get("DTWEXBGS") or {}, cambi.get("EURUSD") or {}
    if dol.get("var_20g") is not None and dol.get("valore"):
        pct = 100 * dol["var_20g"] / (dol["valore"] - dol["var_20g"])
        s = p["soglia_dollaro_20g_pct"]
        motivo = f"dollaro ampio {pct:+.1f}% in 20 giorni".replace(".", ",")
        if eur.get("var_20g") is not None:
            motivo += f"; euro/dollaro {eur['var_20g']:+.1f}%".replace(".", ",")
        righe.append({"tema": "dollaro", "direzione": "più forte" if pct >= s else "più debole" if pct <= -s
                      else "stabile", "motivo": motivo})
    elif eur.get("var_20g") is not None:  # dollaro ampio assente (FRED non risponde): basta l'euro/dollaro
        pct, s = eur["var_20g"], p["soglia_dollaro_20g_pct"]
        righe.append({"tema": "dollaro", "direzione": "più forte" if pct <= -s else "più debole" if pct >= s
                      else "stabile", "motivo": f"euro/dollaro {pct:+.1f}% in 20 giorni (dollaro ampio non disponibile)"
                      .replace(".", ",", 1)})
    return righe


def curve(tassi: dict, p: dict) -> list[dict]:
    """Inclinazione 10-2 anni USA e area euro con lettura (si irripidisce, si appiattisce, ferma)."""
    uscita = []
    for codice, area in (("USA_10_2", "USA"), ("EUR_10_2", "area euro")):
        c = tassi.get(codice)
        if not c:
            continue
        d = c.get("var_20g")
        lettura = ("invertita" if c["valore"] < 0 else "positiva") + (
            "" if d is None else ", si irripidisce" if d >= p["soglia_curva_20g"] else
            ", si appiattisce" if d <= -p["soglia_curva_20g"] else ", ferma")
        uscita.append({"area": area, **c, "lettura": lettura})
    return uscita


# ---------------------------------------------------------------- agenda

def agenda(calendario_eventi: list[dict], oggi: date, p: dict) -> list[dict]:
    fine = oggi + timedelta(days=p["giorni_agenda"])
    visti, uscita = set(), []
    for e in calendario_eventi:
        try:
            g = date.fromisoformat(e.get("giorno", ""))
        except ValueError:
            continue
        if not oggi <= g <= fine or e.get("impatto") != "alto" or e.get("valuta") not in p["valute_agenda"]:
            continue
        if BANCHE_IN_AGENDA.search(f"{e.get('evento', '')} "):
            continue
        chiave = (e.get("evento"), e.get("giorno"), e.get("valuta"))
        if chiave in visti:
            continue
        visti.add(chiave)
        uscita.append({k: e.get(k) for k in ("giorno", "quando", "valuta", "evento", "previsione", "precedente")})
    return sorted(uscita, key=lambda x: (x["giorno"], x.get("quando") or ""))


# ---------------------------------------------------------------- insieme

def componi(oggi: date, fred: dict | None, bce: dict[str, dict[date, float]], fed: dict[str, dict[date, float]],
            calendario: dict[str, dict], mercati: list[dict], eventi: list[dict], p: dict,
            errori: dict | None = None, fonti_fed: dict | None = None) -> dict:
    """Tutto il quadro da dati già scaricati: funzione pura, la provano i test."""
    fred = fred or {}
    q = fred.get("quadro") or {}
    pb = {c: punto(bce.get(c) or {}, SERIE_BCE[c][2], "BCE", pct=c in CAMBI) for c in SERIE_BCE}
    tassi = {
        "FED_BASSO": punto(fed.get("DFEDTARL") or {}, SERIE_FRED["DFEDTARL"], (fonti_fed or {}).get("DFEDTARL", "FRED")),
        "FED_ALTO": punto(fed.get("DFEDTARU") or {}, SERIE_FRED["DFEDTARU"], (fonti_fed or {}).get("DFEDTARU", "FRED")),
        "BCE_DFR": pb["BCE_DFR"], "ESTR": pb["ESTR"],
        "USA_2A": da_quadro(q, "DGS2"), "USA_10A": da_quadro(q, "DGS10"), "USA_30A": da_quadro(q, "DGS30"),
        "EUR_2A": pb["EUR_2A"], "EUR_10A": pb["EUR_10A"], "EUR_30A": pb["EUR_30A"],
    }
    tassi["USA_10_2"] = da_quadro(q, "T10Y2Y")
    tassi["EUR_10_2"] = differenza(tassi["EUR_10A"], tassi["EUR_2A"], "Inclinazione euro 10-2 anni (pp)")
    tassi["DIFF_10A"] = differenza(tassi["USA_10A"], tassi["EUR_10A"], "Differenziale 10 anni USA meno euro (pp)")
    tassi = {k: v for k, v in tassi.items() if v}
    cambi = {c: pb[c] for c in CAMBI if pb[c]}
    if q.get("DTWEXBGS"):
        cambi["DOLLARO"] = {**da_quadro(q, "DTWEXBGS"), "unita": "punti"}
    return {
        "data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "data_fred": fred.get("data"), "tassi": tassi, "curve": curve(tassi, p), "cambi": cambi,
        "mappa": mappa(fred, cambi, p), "riunioni": prossime_riunioni(calendario, oggi, mercati),
        "agenda": agenda(eventi, oggi, p), "giorni_riunioni": p["giorni_riunioni"], "errori": errori or {},
    }


def _num(x: float | None, cifre: int = 2) -> str:
    return "n.d." if x is None else f"{x:.{cifre}f}".replace(".", ",")


def _var(x: float | None, unita: str = "pp") -> str:
    if x is None:
        return "n.d."
    return f"{x:+.2f}".replace(".", ",") + (" pp" if unita == "pp" else "%")


def _giorno(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{GIORNI_IT[d.weekday()]} {d.day}/{d.month}"


def righe_apertura(a: dict) -> list[str]:
    """Le righe (al massimo 6) che il brief copia in apertura così come sono."""
    t, c, r = a["tassi"], a["cambi"], []
    if a["mappa"]:
        r.append("**Mappa**: " + "; ".join(f"{m['tema']} {m['direzione']}" for m in a["mappa"]) + ".")
    pezzi = []
    if t.get("FED_BASSO") and t.get("FED_ALTO"):
        pezzi.append(f"Fed {_num(t['FED_BASSO']['valore'])}-{_num(t['FED_ALTO']['valore'])}%")
    if t.get("BCE_DFR"):
        pezzi.append(f"BCE depositi {_num(t['BCE_DFR']['valore'])}%")
    for k, nome in (("USA_2A", "Treasury 2a"), ("USA_10A", "Treasury 10a"), ("EUR_2A", "euro AAA 2a"),
                    ("EUR_10A", "euro AAA 10a")):
        if t.get(k):
            pezzi.append(f"{nome} {_num(t[k]['valore'])}% ({_var(t[k]['var_20g'])} in 20 g)")
    if t.get("DIFF_10A"):
        pezzi.append(f"differenziale 10a USA-euro {_num(t['DIFF_10A']['valore'])} pp")
    if pezzi:
        r.append("**Tassi**: " + ", ".join(pezzi) + ".")
    if a["curve"]:
        r.append("**Curva 10-2**: " + "; ".join(f"{x['area']} {_var(x['valore'])} ({x['lettura']}, "
                                                f"{_var(x['var_20g'])} in 20 g)" for x in a["curve"]) + ".")
    pezzi = [f"{c[k]['nome'].lower()} {_num(c[k]['valore'], 4 if k == 'EURUSD' else 2)} "
             f"({_var(c[k]['var_20g'], '%')} in 20 g)" for k in ("EURUSD", "EURCHF", "EURJPY") if c.get(k)]
    if c.get("DOLLARO"):
        d = c["DOLLARO"]
        if d.get("var_20g") is not None and d.get("valore"):
            pezzi.append(f"dollaro ampio {_var(100 * d['var_20g'] / (d['valore'] - d['var_20g']), '%')} in 20 g")
    if pezzi:
        r.append("**Cambi**: " + ", ".join(pezzi) + ".")
    vicine = [x for x in a["riunioni"] if x["tra_giorni"] <= a["giorni_riunioni"]]
    altre = [x for x in a["riunioni"] if x["tra_giorni"] > a["giorni_riunioni"]]
    if a["riunioni"]:
        def una(x):
            s = f"{x['nome']} {_giorno(x['giorno'])}"
            if x["tra_giorni"] == 0:
                s += " (oggi, " + x["ora"] + ")"
            if x.get("piu_probabile"):
                pp = x["piu_probabile"]
                if pp["prob"] >= SOGLIA_QUOTE_COMPLETE:
                    s += f": mercato {pp['esito']} al {round(100 * pp['prob'])}%"
                else:  # B-044: nessun esito sopra il 50% vuol dire che manca il mercato vero, non che è incerto
                    s += ": quote Polymarket incomplete"
            if x.get("nota"):
                s += f" ({x['nota']})"
            return s
        testo = "; ".join(una(x) for x in vicine) if vicine else f"nessuna decisione nei prossimi {a['giorni_riunioni']} giorni"
        if altre:
            testo += "; poi " + ", ".join(f"{x['nome']} {_giorno(x['giorno'])}" for x in altre[:3])
        r.append("**Banche centrali**: " + testo + ".")
    if a["agenda"]:
        r.append("**Da guardare**: " + "; ".join(f"{_giorno(e['giorno'])} {e['valuta']} {e['evento']}"
                                                 + (f" (previsto {e['previsione']})" if e.get("previsione") else "")
                                                 for e in a["agenda"][:5]) + ".")
    return r[:6]


def in_markdown(a: dict) -> str:
    r = [f"# Apertura macro del {a['data']}", "",
         "Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del "
         f"{a.get('data_fred') or 'n.d.'}), BCE Data Portal, Polymarket (sensori alternativi), calendario "
         "ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).", ""]
    r += [f"- {x}" for x in righe_apertura(a)] or ["- Nessun dato macro oggi."]
    r += ["", "## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)", ""]
    r += [f"- **{m['tema']}**: {m['direzione']} ({m['motivo']})" for m in a["mappa"]] or ["- n.d."]
    r += ["", "## Tassi e curve", "", "| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |",
          "|---|---|---|---:|---:|---:|"]
    for x in a["tassi"].values():
        r.append(f"| {x['nome']} | {x['fonte']} | {x['data']} | {_num(x['valore'])} | {_var(x['var_5g'])} | "
                 f"{_var(x['var_20g'])} |")
    r += ["", "## Cambi", "", "| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |", "|---|---|---|---:|---:|---:|"]
    for k, x in a["cambi"].items():
        u = "pp" if k == "DOLLARO" else "%"
        r.append(f"| {x['nome']} | {x['fonte']} | {x['data']} | {_num(x['valore'], 4 if abs(x['valore']) < 10 else 2)} | "
                 f"{_var(x['var_5g'], u).replace(' pp', ' punti')} | {_var(x['var_20g'], u).replace(' pp', ' punti')} |")
    r += ["", "## Prossime decisioni delle banche centrali", ""]
    for x in a["riunioni"]:
        ora = f"ore {x['ora']}" if x["ora"][:1].isdigit() else x["ora"]
        quando = {0: "oggi", 1: "domani"}.get(x["tra_giorni"], f"tra {x['tra_giorni']} giorni")
        riga = f"- **{x['nome']}** {_giorno(x['giorno'])}, {ora} ({quando})"
        if x.get("nota"):
            riga += f", {x['nota']}"
        if x["quote"]:
            riga += ": " + ", ".join(f"{q['esito']} {round(100 * q['prob'])}%" for q in x["quote"])
        else:
            riga += ": nessun mercato Polymarket liquido"
        r.append(riga)
    if not a["riunioni"]:
        r.append("- Calendario vuoto: aggiornare `config/banche_centrali.yaml`.")
    if a["errori"]:
        r += ["", "## Serie non disponibili oggi"] + [f"- {k}: {v}" for k, v in a["errori"].items()]
    return "\n".join(r) + "\n"


# ---------------------------------------------------------------- rete e file

def scarica_bce(inizio: date, http: Callable[[str], str] = ms._http) -> tuple[dict, dict]:
    from concurrent.futures import ThreadPoolExecutor

    def una(codice):
        flusso, chiave, _ = SERIE_BCE[codice]
        try:
            return codice, leggi_csv_bce(http(BCE_API.format(flusso=flusso, chiave=chiave, inizio=inizio))), None
        except Exception as e:  # noqa: BLE001
            return codice, None, f"{type(e).__name__}: {e}"[:200]
    dati, errori = {}, {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for c, serie, err in pool.map(una, list(SERIE_BCE)):
            if err:
                errori[c] = err
            else:
                dati[c] = serie
    return dati, errori


def _ultimo_json(cartella: Path) -> dict | None:
    file = sorted(cartella.glob("????-??-??.json")) if cartella.is_dir() else []
    try:
        d = json.loads(file[-1].read_text(encoding="utf-8")) if file else None
    except (ValueError, OSError):
        return None
    return d if isinstance(d, dict) else None


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True,
             http: Callable[[str], str] = ms._http) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    inizio = oggi - timedelta(days=p["giorni_storia"])
    bce, err_bce = scarica_bce(inizio, http)
    from .ricambi_fred import scarica_con_ricambi

    fed, err_fed, fonti_fed = scarica_con_ricambi(SERIE_FRED, inizio, http, oggi)
    cartella = config.cartella_dati
    fred = _ultimo_json(cartella / "macro")
    alt = _ultimo_json(cartella / "alternativi") or {}
    cal = _ultimo_json(cartella / "calendario") or {}
    bc = _ultimo_json(cartella / "banche_centrali") or {}
    errori = {**err_bce, **err_fed}
    if not fred:
        errori["desk macro"] = "nessun file in dati/macro: lanciare prima `desk macro`"
    esito = componi(oggi, fred, bce, fed, carica_calendario(config.radice),
                    unisci_mercati(bc.get("polymarket"), alt.get("polymarket")),
                    cal.get("macro") or [], p, errori, fonti_fed)
    if scrivi:
        (cartella / "macro").mkdir(parents=True, exist_ok=True)
        (cartella / "macro" / "apertura.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
        (cartella / "macro" / "apertura.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito
