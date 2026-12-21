"""Sensori macro gratuiti da FRED (CSV pubblico, senza chiave) e sorprese dei dati.

- **curva**: Treasury 3 mesi, 2, 10 e 30 anni; inclinazioni 10-2 e 10-3 mesi.
- **credito**: spread high yield e investment grade USA (ICE BofA, via FRED).
- **condizioni finanziarie**: NFCI della Fed di Chicago (settimanale, sopra zero = più strette della media) e indice di
  stress della Fed di St. Louis.
- **inflazione e tassi reali**: breakeven a 5 e 10 anni, rendimento reale a 10 anni; **dollaro** ampio pesato.
- **sorprese**: per i dati USA principali, il valore uscito (FRED) contro la previsione del calendario archiviato da
  `desk calendario` (Forex Factory). È una stima: il mese di riferimento si ricava dalla data di uscita.

Il **semaforo** somma pochi punti leggibili (curva, credito, condizioni, tassi reali) in distensione, neutro o
tensione; il CIO e l'agente macro lo affiancano al regime del cockpit. Regole pure; la rete è in `scarica_fred`.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Iterable
from urllib.request import Request, urlopen

from .alternativi import UA_PREDEFINITO
from .config import Config

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={serie}&cosd={inizio}"

SERIE: dict[str, str] = {
    "DGS3MO": "Treasury 3 mesi (%)", "DGS2": "Treasury 2 anni (%)", "DGS10": "Treasury 10 anni (%)",
    "DGS30": "Treasury 30 anni (%)", "T10Y2Y": "Inclinazione 10-2 anni (pp)", "T10Y3M": "Inclinazione 10 anni-3 mesi (pp)",
    "BAMLH0A0HYM2": "Spread high yield USA (pp)", "BAMLC0A0CM": "Spread investment grade USA (pp)",
    "NFCI": "Condizioni finanziarie Chicago Fed (NFCI)", "STLFSI4": "Stress finanziario St. Louis Fed",
    "T5YIE": "Inflazione attesa 5 anni (%)", "T10YIE": "Inflazione attesa 10 anni (%)",
    "DFII10": "Rendimento reale 10 anni (%)", "DTWEXBGS": "Dollaro ampio pesato (indice)",
}

# Titolo del calendario Forex Factory -> (serie FRED, trasformazione)
SORPRESE: dict[str, tuple[str, str]] = {
    "CPI m/m": ("CPIAUCSL", "pct"), "Core CPI m/m": ("CPILFESL", "pct"),
    "PPI m/m": ("PPIFIS", "pct"), "Core PPI m/m": ("PPICOR", "pct"),
    "Retail Sales m/m": ("RSAFS", "pct"), "Core Retail Sales m/m": ("RSFSXMV", "pct"),
    "Non-Farm Employment Change": ("PAYEMS", "diff"), "Unemployment Rate": ("UNRATE", "livello"),
    "Core PCE Price Index m/m": ("PCEPILFE", "pct"), "Industrial Production m/m": ("INDPRO", "pct"),
}

PREDEFINITI: dict[str, Any] = {
    "giorni_storia": 400,
    "soglia_hy_20g": 0.5, "soglia_10a_5g": 0.25, "soglia_dollaro_20g_pct": 2.0, "soglia_breakeven_20g": 0.2,
    "hy_alto": 5.0, "hy_basso": 3.5, "nfci_largo": -0.4, "soglia_reale_20g": 0.3,
    "giorni_sorprese": 45,
}


def parametri(config: Config) -> dict[str, Any]:
    return {**PREDEFINITI, **(config.dati.get("macro_sensori") or {})}


# ---------------------------------------------------------------- serie

def leggi_csv_fred(testo: str) -> dict[date, float]:
    """CSV di fredgraph: prima colonna la data, seconda il valore ('.' = mancante)."""
    righe = list(csv.reader(io.StringIO(testo)))
    serie = {}
    for r in righe[1:]:
        if len(r) < 2:
            continue
        try:
            serie[date.fromisoformat(r[0])] = float(r[1])
        except ValueError:
            continue
    return serie


def _ultimo(serie: dict[date, float], prima_di: date | None = None) -> tuple[date, float] | None:
    date_ = sorted(d for d in serie if prima_di is None or d <= prima_di)
    return (date_[-1], serie[date_[-1]]) if date_ else None


def variazione(serie: dict[date, float], giorni: int) -> float | None:
    """Ultimo valore meno il valore di `giorni` giorni di calendario prima (o il primo precedente)."""
    u = _ultimo(serie)
    if not u:
        return None
    prima = _ultimo(serie, u[0] - timedelta(days=giorni))
    return round(u[1] - prima[1], 4) if prima else None


def quadro(dati: dict[str, dict[date, float]]) -> dict[str, dict]:
    uscita = {}
    for codice, nome in SERIE.items():
        s = dati.get(codice) or {}
        u = _ultimo(s)
        if not u:
            continue
        uscita[codice] = {"nome": nome, "data": u[0].isoformat(), "valore": round(u[1], 3),
                          "var_5g": variazione(s, 7), "var_20g": variazione(s, 28)}
    return uscita


def semaforo(q: dict[str, dict], p: dict | None = None) -> dict:
    p = {**PREDEFINITI, **(p or {})}
    punti: list[tuple[str, int]] = []

    def v(codice, campo="valore"):
        return (q.get(codice) or {}).get(campo)
    if v("T10Y2Y") is not None:
        punti.append(("curva 10-2 invertita" if v("T10Y2Y") < 0 else "curva 10-2 positiva", -1 if v("T10Y2Y") < 0 else 0))
    hy, dhy = v("BAMLH0A0HYM2"), v("BAMLH0A0HYM2", "var_20g")
    if hy is not None:
        if hy >= p["hy_alto"] or (dhy or 0) >= p["soglia_hy_20g"]:
            punti.append((f"spread high yield {hy:.2f} ({_segno(dhy)} in 20 giorni)", -1))
        elif hy <= p["hy_basso"] and (dhy or 0) <= 0:
            punti.append((f"spread high yield basso e in calo ({hy:.2f})", 1))
    nfci = v("NFCI")
    if nfci is not None:
        if nfci > 0:
            punti.append((f"condizioni finanziarie più strette della media (NFCI {nfci:+.2f})", -1))
        elif nfci <= p["nfci_largo"]:
            punti.append((f"condizioni finanziarie larghe (NFCI {nfci:+.2f})", 1))
    if (v("STLFSI4") or -1) > 0:
        punti.append((f"stress finanziario sopra la media ({v('STLFSI4'):+.2f})", -1))
    if (v("DFII10", "var_20g") or 0) >= p["soglia_reale_20g"]:
        punti.append((f"tassi reali a 10 anni in salita ({_segno(v('DFII10', 'var_20g'))} in 20 giorni)", -1))
    totale = sum(x for _, x in punti)
    stato = "distensione" if totale >= 1 else ("tensione" if totale <= -2 else "neutro")
    return {"stato": stato, "punteggio": totale, "motivi": [m for m, x in punti if x]}


def _segno(x: float | None) -> str:
    return "n.d." if x is None else f"{x:+.2f}".replace(".", ",")


def segnali(q: dict[str, dict], dati: dict[str, dict[date, float]], p: dict | None = None) -> list[dict]:
    p = {**PREDEFINITI, **(p or {})}
    out = []

    def add(tipo, msg):
        out.append({"ticker": None, "tipo": tipo, "forza": "media", "messaggio": msg})
    if (d := (q.get("BAMLH0A0HYM2") or {}).get("var_20g")) is not None and abs(d) >= p["soglia_hy_20g"]:
        add("credito_spread", f"Spread high yield {'in allargamento' if d > 0 else 'in restringimento'}: "
                              f"{_segno(d)} pp in 20 giorni, ora {q['BAMLH0A0HYM2']['valore']:.2f}")
    if (d := (q.get("DGS10") or {}).get("var_5g")) is not None and abs(d) >= p["soglia_10a_5g"]:
        add("tassi_10a", f"Treasury 10 anni {_segno(d)} pp in una settimana, ora {q['DGS10']['valore']:.2f}%")
    if (d := (q.get("T5YIE") or {}).get("var_20g")) is not None and abs(d) >= p["soglia_breakeven_20g"]:
        add("inflazione_attesa", f"Inflazione attesa a 5 anni {_segno(d)} pp in 20 giorni, ora {q['T5YIE']['valore']:.2f}%")
    s = dati.get("DTWEXBGS") or {}
    u, prima = _ultimo(s), None
    if u:
        prima = _ultimo(s, u[0] - timedelta(days=28))
    if u and prima and abs(100 * (u[1] / prima[1] - 1)) >= p["soglia_dollaro_20g_pct"]:
        add("dollaro", f"Dollaro ampio {100 * (u[1] / prima[1] - 1):+.1f}% in 20 giorni".replace(".", ","))
    for codice, nome in (("T10Y2Y", "Curva 10-2"), ("NFCI", "NFCI")):
        serie = dati.get(codice) or {}
        u = _ultimo(serie)
        prima = _ultimo(serie, u[0] - timedelta(days=28)) if u else None
        if u and prima and (u[1] < 0) != (prima[1] < 0):
            add(f"cambio_segno_{codice.lower()}", f"{nome} ha cambiato segno in 20 giorni: da {prima[1]:+.2f} a {u[1]:+.2f}")
    return out


# ---------------------------------------------------------------- sorprese

def numero_calendario(testo: str) -> float | None:
    m = re.match(r"\s*(-?[\d.]+)\s*([KMB%]?)", testo or "")
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def valore_uscito(serie: dict[date, float], trasformazione: str, uscita: date) -> tuple[date, float] | None:
    """L'osservazione più recente con data (inizio del mese di riferimento) entro 70 giorni prima dell'uscita."""
    date_ = sorted(d for d in serie if uscita - timedelta(days=70) <= d < uscita)
    if not date_:
        return None
    d = date_[-1]
    tutte = sorted(serie)
    i = tutte.index(d)
    if trasformazione == "livello":
        return d, round(serie[d], 3)
    if i == 0:
        return None
    prec = serie[tutte[i - 1]]
    if trasformazione == "diff":
        return d, round(serie[d] - prec, 1)
    return d, round(100 * (serie[d] / prec - 1), 2)


def sorprese(eventi: Iterable[dict], dati: dict[str, dict[date, float]], oggi: date, p: dict | None = None) -> dict:
    """Eventi del calendario già usciti, con previsione, confrontati con il valore FRED. Indice = somma dei segni."""
    p = {**PREDEFINITI, **(p or {})}
    righe, visti = [], set()
    for e in eventi:
        if e.get("valuta") != "USD" or e.get("evento") not in SORPRESE:
            continue
        giorno = date.fromisoformat(e["giorno"])
        if giorno >= oggi or (oggi - giorno).days > p["giorni_sorprese"] or (e["evento"], giorno) in visti:
            continue
        visti.add((e["evento"], giorno))
        prev = numero_calendario(e.get("previsione", ""))
        codice, trasf = SORPRESE[e["evento"]]
        uscito = valore_uscito(dati.get(codice) or {}, trasf, giorno)
        if prev is None or uscito is None:
            continue
        diff = round(uscito[1] - prev, 3)
        # Per la disoccupazione un valore più alto del previsto è una sorpresa negativa per la crescita.
        segno = (diff > 0) - (diff < 0)
        if e["evento"] == "Unemployment Rate":
            segno = -segno
        righe.append({"evento": e["evento"], "uscita": giorno.isoformat(), "riferimento": uscito[0].isoformat(),
                      "previsto": prev, "uscito": uscito[1], "differenza": diff, "segno": segno})
    righe.sort(key=lambda r: r["uscita"])
    return {"eventi": righe, "indice": sum(r["segno"] for r in righe), "n": len(righe)}


def eventi_archiviati(cartella) -> list[dict]:
    eventi = []
    if not cartella.is_dir():
        return eventi
    for f in sorted(cartella.glob("????-??-??.json")):
        try:
            eventi += json.loads(f.read_text(encoding="utf-8")).get("macro", [])
        except (ValueError, OSError):
            continue
    return eventi


# ---------------------------------------------------------------- rete e insieme

def _http(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": UA_PREDEFINITO}), timeout=45) as r:
        return r.read(10_000_000).decode("utf-8")


def scarica_fred(codici: Iterable[str], inizio: date, http: Callable[[str], str] = _http) -> tuple[dict, dict]:
    """FRED risponde lento ai server di GitHub (fino a 20-30 secondi a serie): le serie si scaricano in parallelo."""
    from concurrent.futures import ThreadPoolExecutor

    def una(c):
        try:
            return c, leggi_csv_fred(http(FRED.format(serie=c, inizio=inizio.isoformat()))), None
        except Exception as e:  # noqa: BLE001
            return c, None, f"{type(e).__name__}: {e}"[:200]
    dati, errori = {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for c, serie, errore in pool.map(una, list(codici)):
            if errore:
                errori[c] = errore
            else:
                dati[c] = serie
    return dati, errori


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True,
             http: Callable[[str], str] = _http) -> dict:
    oggi = oggi or date.today()
    p = parametri(config)
    codici = list(SERIE) + sorted({c for c, _ in SORPRESE.values()})
    from .ricambi_fred import scarica_con_ricambi

    dati, errori, fonti = scarica_con_ricambi(codici, oggi - timedelta(days=p["giorni_storia"]), http, oggi)
    q = quadro(dati)
    for c, x in q.items():
        x["fonte"] = fonti.get(c, "FRED")
    esito = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "quadro": q, "semaforo": semaforo(q, p), "segnali": segnali(q, dati, p),
             "sorprese": sorprese(eventi_archiviati(config.cartella_dati / "calendario"), dati, oggi, p),
             "fonti_ricambio": {c: f for c, f in fonti.items() if c in q}, "errori": errori}
    if scrivi:
        cartella = config.cartella_dati / "macro"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
        (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def in_markdown(e: dict) -> str:
    s = e["semaforo"]
    ricambi = e.get("fonti_ricambio") or {}
    fonte = "Fonte: FRED (St. Louis Fed), CSV pubblico; date per serie."
    if ricambi:
        fonte += " FRED non disponibile per alcune serie, prese da: " + ", ".join(
            f"{c} ({f})" for c, f in sorted(ricambi.items())) + "."
    r = [f"# Sensori macro del {e['data']}", "", fonte, "",
         f"**Semaforo: {s['stato']}** (punteggio {s['punteggio']:+d})"]
    r += [f"- {m}" for m in s["motivi"]] or ["- nessun punto oltre le soglie"]
    r += ["", "## Segnali"] + ([f"- {x['messaggio']}" for x in e["segnali"]] or ["- Nessun segnale oltre le soglie."])
    r += ["", "## Quadro", "", "| Serie | Data | Valore | 5 giorni | 20 giorni |", "|---|---|---:|---:|---:|"]
    for c, x in e["quadro"].items():
        r.append(f"| {x['nome']} | {x['data']} | {x['valore']} | {_segno(x['var_5g'])} | {_segno(x['var_20g'])} |")
    so = e["sorprese"]
    r += ["", f"## Sorprese dei dati USA (ultimi {PREDEFINITI['giorni_sorprese']} giorni; indice {so['indice']:+d} su "
              f"{so['n']})"]
    if not so["eventi"]:
        r.append("- Nessun dato con previsione archiviata (il calendario si archivia dal 14/12).")
    for x in so["eventi"]:
        r.append(f"- {x['uscita']} {x['evento']}: uscito {x['uscito']} contro {x['previsto']} previsto "
                 f"({'meglio' if x['segno'] > 0 else 'peggio' if x['segno'] < 0 else 'in linea'}; stima, "
                 f"mese {x['riferimento'][:7]})")
    if e["errori"]:
        r += ["", "## Serie non disponibili oggi"] + [f"- {k}: {v}" for k, v in e["errori"].items()]
    return "\n".join(r) + "\n"
