"""B-077. Revisioni delle stime di utili e ricavi, e divergenza tra prezzo e stime.

Gira nel motore del mattino pubblico (`desk mattino-pubblico`) sui titoli di `config/simboli_mercato.txt` e scrive
`dati/stime/<data>.json` (archivio), `ultimo.json` e `ultimo.md`. Il privato li riporta con `desk mattino-importa`,
che aggiunge le etichette book/tesi e le righe per il brief (`etichetta`).

- **Utili per azione**: Yahoo dà la stima di oggi e di 7, 30 e 90 giorni fa, quindi le revisioni ci sono dal primo
  giorno. Con stime negative la variazione si misura sul valore assoluto: una perdita attesa che si riduce è «su».
- **Ricavi**: Yahoo dà solo la stima di oggi. Il confronto usa l'archivio del desk e parte quando ci sono abbastanza
  giorni. Se nel frattempo cambia l'esercizio di riferimento (si sposta la base dell'anno prima) non si confronta.
- **Orizzonte**: il prossimo esercizio (`+1y`), perché a fine anno quello in corso è quasi tutto noto.
- **B-182**: la partenza del prezzo è la media delle chiusure a ±2 giorni da 30 giorni fa (una sola chiusura può
  cadere su un minimo); sotto un utile di 0,10 niente percentuale ma la variazione in valore; un taglio o un rialzo
  oltre il 10% senza nessuna revisione contata nello stesso verso è «da verificare» (dati di Yahoo ribasati).
- **Divergenza**: a 30 giorni il prezzo va da una parte e le stime dall'altra. È un invito a guardare, non un segnale
  di trading: il desk non l'ha ancora provata su una storia.

Fonte: Yahoo Finance (consenso degli analisti) via yfinance, gratuita. La rete sta solo in `scarica_titolo`.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

PERIODI = ("0q", "0y", "+1y")
PERIODO = "+1y"
GIORNI = (7, 30, 90)
PREDEFINITI: dict[str, Any] = {
    "base_minima_eps": 0.10,      # sotto, la percentuale non vuol dire niente: si guarda la variazione in valore (B-182)
    "salto_sospetto_pct": 100.0,  # oltre, forse split o cambio di valuta: da verificare, niente segnali
    "salto_senza_conteggi_pct": 10.0,  # oltre, con zero revisioni contate nello stesso verso: da verificare (B-182)
    "finestra_prezzo": 2,         # partenza del prezzo = media delle chiusure a ±N giorni dal giorno di 30 fa (B-182)
    "tolleranza_archivio": 5,     # giorni di scarto ammessi quando si cerca la foto di N giorni fa
    "cambio_base_pct": 1.0,       # base dell'anno prima spostata oltre l'1%: esercizio diverso
    "prezzo_vecchio_giorni": 6,   # ultima chiusura più vecchia: niente mossa del prezzo
    "soglia_revisione_pct": 5.0,
    "min_analisti": 3,
    "divergenza_prezzo_pct": 8.0,
    "divergenza_stime_pct": 3.0,
    "max_righe_brief": 2,
}


def _f(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


# ---------------------------------------------------------------- calcolo

def fotografa(trend: dict[str, dict], conteggi: dict[str, dict], ricavi: dict[str, dict]) -> dict:
    """Le tabelle di Yahoo (periodo → colonne) nella foto compatta che va in archivio; {} se non ci sono stime."""
    foto: dict[str, dict] = {}
    for per in PERIODI:
        t, c, r = trend.get(per) or {}, conteggi.get(per) or {}, ricavi.get(per) or {}
        voce: dict[str, Any] = {}
        if _f(t.get("current")) is not None:
            voce["eps"] = {"oggi": _f(t.get("current")), **{str(g): _f(t.get(f"{g}daysAgo")) for g in GIORNI}}
            voce["alzate"], voce["tagliate"] = int(_f(c.get("upLast30days")) or 0), int(_f(c.get("downLast30days")) or 0)
        if _f(r.get("avg")) is not None:
            voce["ricavi"], voce["base"] = _f(r["avg"]), _f(r.get("yearAgoRevenue"))
            voce["analisti"] = int(_f(r.get("numberOfAnalysts")) or 0)
            voce["valuta"] = r.get("currency") if isinstance(r.get("currency"), str) else None
        if voce:
            foto[per] = voce
    return foto


def variazione(ora: float | None, prima: float | None, base_minima: float = 0.0) -> float | None:
    if ora is None or prima is None or prima == 0 or abs(prima) < base_minima:
        return None
    return round(100 * (ora - prima) / abs(prima), 1)


def _foto_di(archivio: dict[str, dict], ticker: str, giorno: date, tolleranza: int) -> dict:
    """La foto più recente del titolo non dopo `giorno`, al massimo `tolleranza` giorni prima."""
    for i in range(tolleranza + 1):
        foto = (archivio.get((giorno - timedelta(days=i)).isoformat()) or {}).get(ticker)
        if foto:
            return foto
    return {}


def _var_ricavi(ora: dict, prima: dict, p: dict) -> float | None:
    b0, b1 = prima.get("base"), ora.get("base")
    if not b0 or not b1 or abs(b1 / b0 - 1) * 100 > p["cambio_base_pct"] or ora.get("valuta") != prima.get("valuta"):
        return None
    return variazione(ora.get("ricavi"), prima.get("ricavi"))


def mossa_prezzo(chiusure: dict[str, float], oggi: date, giorni: int, vecchio: int = 6,
                 finestra: int = 2) -> float | None:
    """Ultima chiusura contro la media delle chiusure tra `giorni`+`finestra` e `giorni`−`finestra` giorni fa.

    B-182: una sola chiusura di partenza può cadere su un minimo (il 20/11/2026 per i miner) e gonfiare la mossa.
    Se nella finestra non c'è nessuna seduta vale l'ultima chiusura prima della finestra."""
    serie = {g: v for g, v in chiusure.items() if v and g <= oggi.isoformat()}
    if not serie or max(serie) < (oggi - timedelta(days=vecchio)).isoformat():
        return None
    dal = (oggi - timedelta(days=giorni + finestra)).isoformat()
    al = (oggi - timedelta(days=giorni - finestra)).isoformat()
    dentro = [serie[g] for g in serie if dal <= g <= al and g < max(serie)]
    if dentro:
        return variazione(serie[max(serie)], sum(dentro) / len(dentro))
    prima = [g for g in serie if g < dal]
    return variazione(serie[max(serie)], serie[max(prima)]) if prima else None


def riga(ticker: str, foto: dict, archivio: dict[str, dict], chiusure: dict[str, float], oggi: date,
         p: dict | None = None) -> dict:
    """Una riga della tavola: revisioni a 7/30/90 giorni sul prossimo esercizio e mossa del prezzo a 30 giorni."""
    p = {**PREDEFINITI, **(p or {})}
    v = foto.get(PERIODO) or {}
    eps = v.get("eps") or {}
    utili = {str(g): variazione(eps.get("oggi"), eps.get(str(g)), p["base_minima_eps"]) for g in GIORNI}
    valore_30 = (round(eps["oggi"] - eps["30"], 4) if eps.get("oggi") is not None and eps.get("30") is not None
                 else None)
    su, giu = v.get("alzate", 0), v.get("tagliate", 0)
    v30 = utili["30"]
    senza_conteggi = v30 is not None and abs(v30) >= p["salto_senza_conteggi_pct"] and (su if v30 > 0 else giu) == 0
    ricavi = {str(g): _var_ricavi(v, _foto_di(archivio, ticker, oggi - timedelta(days=g), p["tolleranza_archivio"])
                                  .get(PERIODO) or {}, p) for g in GIORNI}
    return {"ticker": ticker, "eps": eps.get("oggi"), "eps_30g": eps.get("30"), "in_perdita": (eps.get("oggi") or 0) < 0, "utili": utili,
            "alzate": v.get("alzate", 0), "tagliate": v.get("tagliate", 0), "ricavi_attesi": v.get("ricavi"),
            "valuta": v.get("valuta"), "ricavi": ricavi,
            "utili_valore_30g": valore_30,
            "prezzo_30g": mossa_prezzo(chiusure, oggi, 30, p["prezzo_vecchio_giorni"], p["finestra_prezzo"]),
            "da_verificare": senza_conteggi or any(abs(x) > p["salto_sospetto_pct"]
                                                   for x in (*utili.values(), *ricavi.values()) if x is not None)}


def segnali(righe: list[dict], p: dict | None = None) -> list[dict]:
    """Revisioni forti e condivise, e divergenze a 30 giorni; le divergenze prima."""
    p = {**PREDEFINITI, **(p or {})}
    out = []
    for r in righe:
        var, prezzo, su, giu = r["utili"]["30"], r["prezzo_30g"], r["alzate"], r["tagliate"]
        if var is None or r["da_verificare"]:
            continue
        concordi = su > giu if var > 0 else giu > su
        stima = (f"utile atteso del prossimo esercizio da {r['eps_30g']:.2f} a {r['eps']:.2f} per azione "
                 f"({var:+.1f}% in 30 giorni; stime alzate {su}, tagliate {giu})")
        if prezzo is not None and concordi and abs(var) >= p["divergenza_stime_pct"] and \
                abs(prezzo) >= p["divergenza_prezzo_pct"] and (prezzo > 0) != (var > 0):
            tipo = "prezzo_su_stime_giu" if prezzo > 0 else "prezzo_giu_stime_su"
            out.append({"ticker": r["ticker"], "tipo": tipo, "peso": abs(prezzo) + abs(var),
                        "messaggio": f"{r['ticker']}: prezzo {prezzo:+.1f}% ma {stima}"})
        if concordi and abs(var) >= p["soglia_revisione_pct"] and max(su, giu) >= p["min_analisti"]:
            out.append({"ticker": r["ticker"], "tipo": "revisione_su" if var > 0 else "revisione_giu",
                        "peso": abs(var), "messaggio": f"{r['ticker']}: {stima}"})
    return sorted(out, key=_ordine)


def _ordine(s: dict) -> tuple:
    return (not (s.get("nel_book") or s.get("con_tesi")), not s.get("nel_book", False),
            not s["tipo"].startswith("prezzo"), -s["peso"], s["ticker"])


# ---------------------------------------------------------------- giro pubblico

def titoli(simboli: list[str]) -> list[str]:
    """Via indici, cambi, futures e cripto; gli ETF si scoprono dopo, perché Yahoo non ha stime per loro."""
    return [s for s in simboli if not s.startswith("^") and "=" not in s and not s.endswith(("-USD", ".NYB"))]


def leggi_archivio(cartella: Path, oggi: date) -> dict[str, dict]:
    """Data → foto dei titoli, solo i giorni che servono per i confronti (gli ultimi 100)."""
    dal, out = (oggi - timedelta(days=max(GIORNI) + 10)).isoformat(), {}
    for f in sorted(cartella.glob("????-??-??.json")) if cartella.is_dir() else []:
        if dal <= f.stem < oggi.isoformat():
            try:
                out[f.stem] = json.loads(f.read_text(encoding="utf-8")).get("foto") or {}
            except ValueError:
                continue
    return out


def _segnali_di_prima(cartella: Path, oggi: date) -> set[tuple[str, str]]:
    file = [f for f in sorted(cartella.glob("????-??-??.json")) if f.stem < oggi.isoformat()]
    if not file:
        return set()
    try:
        prima = json.loads(file[-1].read_text(encoding="utf-8")).get("segnali") or []
    except ValueError:
        return set()
    return {(s["ticker"], s["tipo"]) for s in prima}


def scarica_titolo(ticker: str) -> dict:  # pragma: no cover - rete
    import yfinance as yf

    from .trimestrali import _tabella_dict

    tk = yf.Ticker(ticker)
    return fotografa(_tabella_dict(tk.eps_trend), _tabella_dict(tk.eps_revisions), _tabella_dict(tk.revenue_estimate))


def _scrivi(cartella: Path, esito: dict) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "ultimo.json").write_text(
        json.dumps({k: v for k, v in esito.items() if k != "foto"}, ensure_ascii=False, indent=1), encoding="utf-8")
    (cartella / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")


def raccogli(config, oggi: date | None = None, simboli: list[str] | None = None,
             scarica: Callable[[str], dict] = scarica_titolo) -> dict:
    from .mercato_pubblico import FILE_CHIUSURE, FILE_SIMBOLI, leggi_simboli

    oggi = oggi or date.today()
    foto, senza, errori = {}, [], {}
    for t in titoli(simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)):
        try:
            f = scarica(t)
        except Exception as e:  # noqa: BLE001 - la fonte gratuita a volte fallisce
            errori[t] = f"{type(e).__name__}: {e}"[:200]
            continue
        if f:
            foto[t] = f
        else:
            senza.append(t)
    if not foto:  # l'ultimo file buono resta dov'è
        raise ValueError(f"nessuna stima scaricata ({len(errori)} errori, es. {next(iter(errori.values()), '-')})")
    cartella = config.cartella_dati / "stime"
    archivio = leggi_archivio(cartella, oggi)
    prezzi = config.radice / FILE_CHIUSURE
    chiusure = (json.loads(prezzi.read_text(encoding="utf-8")).get("simboli") or {}) if prezzi.is_file() else {}
    righe = [riga(t, f, archivio, (chiusure.get(t) or {}).get("chiusure") or {}, oggi) for t, f in sorted(foto.items())]
    prima = _segnali_di_prima(cartella, oggi) if archivio else set()
    esito = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "fonte": "Yahoo Finance, consenso degli analisti", "giorni_archivio": len(archivio) + 1, "righe": righe,
             "segnali": [{**s, "nuovo": (s["ticker"], s["tipo"]) not in prima} for s in segnali(righe)],
             "senza_stime": senza, "errori": errori, "foto": foto}
    _scrivi(cartella, esito)
    (cartella / f"{oggi.isoformat()}.json").write_text(
        json.dumps({k: esito[k] for k in ("data", "creato", "foto", "segnali")}, ensure_ascii=False,
                   separators=(",", ":")), encoding="utf-8")
    return esito


# ---------------------------------------------------------------- ritorno nel privato

def _segna_fuori_guida(config, esito: dict) -> None:
    """B-206: ricavi attesi fuori dalla forchetta della società, solo nel privato dove ci sono le guide."""
    from . import guida_ricavi as gr

    cartella, oggi = config.cartella_dati, date.fromisoformat(esito["data"])
    guide = gr.leggi(config)
    archivio = cartella / "stime" / f"{esito['data']}.json"
    foto = json.loads(archivio.read_text(encoding="utf-8")).get("foto") or {} if archivio.is_file() else {}
    for r in esito["righe"]:
        r["fuori_guida"] = gr.fuori_guida(guide.get(r["ticker"]), foto.get(r["ticker"]) or {}, oggi)
    if guide:
        (cartella / gr.CARTELLA / "ultimo.md").write_text(gr.in_markdown(guide, foto, oggi), encoding="utf-8")


def etichetta(config, universo: dict[str, list[str]]) -> dict | None:
    """Nel privato: etichette book/tesi e righe per il brief, solo segnali nuovi e una riga per titolo."""
    f = config.cartella_dati / "stime" / "ultimo.json"
    if not f.is_file():
        return None
    esito = json.loads(f.read_text(encoding="utf-8"))
    for s in (*esito["righe"], *esito["segnali"]):
        s["nel_book"], s["con_tesi"] = s["ticker"] in universo["book"], s["ticker"] in universo["tesi"]
    _segna_fuori_guida(config, esito)
    esito["segnali"].sort(key=_ordine)
    per_titolo: dict[str, str] = {}
    for s in esito["segnali"]:
        if s["nuovo"] and (s["nel_book"] or s["con_tesi"]):
            per_titolo.setdefault(s["ticker"], f"{s['messaggio']} [{'book' if s['nel_book'] else 'tesi'}]")
    esito["righe_brief"] = list(per_titolo.values())[:PREDEFINITI["max_righe_brief"]]
    _scrivi(f.parent, esito)
    return esito


def _pct(v: float | None) -> str:
    return "–" if v is None else f"{v:+.1f}%"


def in_markdown(e: dict) -> str:
    out = [f"# Revisioni delle stime del {e['data']}", "",
           f"Fonte: {e['fonte']}. Prossimo esercizio; variazioni a 7, 30 e 90 giorni. I ricavi si confrontano con "
           f"l'archivio del desk (giorni salvati: {e['giorni_archivio']}), quindi si riempiono col tempo.", ""]
    if e.get("righe_brief"):
        out += ["## Per il brief", ""] + [f"- {r}" for r in e["righe_brief"]] + [""]
    out += ["## Segnali", ""]
    for s in e["segnali"]:
        dove = " **[book]**" if s.get("nel_book") else " [tesi]" if s.get("con_tesi") else ""
        out.append(f"- {s['messaggio']}{dove}{' (nuovo)' if s['nuovo'] else ''}")
    if not e["segnali"]:
        out.append("- Nessuna revisione o divergenza oltre le soglie.")
    fuori = [(r["ticker"], f) for r in e["righe"] for f in r.get("fuori_guida") or []]
    if fuori:
        from .guida_ricavi import messaggio

        out += ["", "## Fuori dalla guida", "", "Consenso dei ricavi oltre il 5% fuori dalla forchetta della società: "
                "capire perché prima di usarlo in un multiplo (acquisizioni non contate, esercizi diversi).", ""]
        out += [f"- {messaggio(t, f)} (fonte: {f['fonte']})" for t, f in fuori]
    out += ["", "## Tavola", "",
            "| Titolo | Utile atteso | 7 g | 30 g | 90 g | Alzano / tagliano | Ricavi 30 g | Prezzo 30 g |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(e["righe"], key=lambda r: (r["utili"]["30"] is None, r["utili"]["30"] or 0)):
        eps = "–" if r["eps"] is None else f"{r['eps']:.2f}"
        nota = " (da verificare)" if r["da_verificare"] else " (in perdita)" if r["in_perdita"] else ""
        if r["utili"]["30"] is None and r.get("utili_valore_30g"):  # base quasi zero: la variazione in valore
            nota += f" (utile {r['utili_valore_30g']:+.2f} in 30 g, base sotto la soglia)"
        out.append(f"| {r['ticker']}{nota} | {eps} | {_pct(r['utili']['7'])} | {_pct(r['utili']['30'])} | "
                   f"{_pct(r['utili']['90'])} | {r['alzate']} / {r['tagliate']} | {_pct(r['ricavi']['30'])} | "
                   f"{_pct(r['prezzo_30g'])} |")
    if e["errori"]:
        out += ["", f"Non scaricati oggi: {', '.join(sorted(e['errori']))}."]
    return "\n".join(out) + "\n"
