"""Analista materie prime e tassi, parte in Python: oro, argento, petrolio, gas, rame e curve dei Treasury.

- **materie prime** (futures continui Yahoo GC=F, SI=F, CL=F, BZ=F, NG=F, HG=F): livello, 20/60 sedute, range a un
  anno, volatilità a 3 mesi, tendenza (prezzo contro media a 200 sedute) e momento 12-1 mesi;
- **posizionamento**: CFTC Disaggregated (API pubblica Socrata), netto dei «managed money» in % dell'open interest e
  percentile su 3 anni (oro, argento, WTI, gas, rame; il Brent è su ICE e non c'è);
- **rapporti**: oro/argento e rame/oro (termometro della crescita) con il percentile su 5 anni; legame dell'oro con il
  tasso reale a 10 anni (beta e correlazione a 60 sedute delle variazioni) e del petrolio con l'inflazione attesa;
- **tassi**: Treasury 2, 10, 30 anni, inclinazioni 10-2 e 30-10, tasso reale e breakeven a 10 anni (FRED o ricambi);
- **idee a regole**, mai opinioni: «tendenza» (momento 12-1 e media a 200 concordi, managed money non già affollato da
  quella parte), «inversione» (folla estrema nel verso della tendenza e ultime 20 sedute contro), «rapporto estremo»
  (oro/argento oltre il 95° o sotto il 5° percentile a 5 anni), «curva» (10-2 che si muove oltre la soglia in 60 giorni,
  nel verso del movimento). Ingresso, stop a 1,5 deviazioni mensili, obiettivo 2×, 60 giorni, nozionale dal tetto per idea (solo nel privato).

Le probabilità e il giudizio li mette l'analista (subagente `materie`). Esce in `dati/materie/`. Solo fonti gratuite;
la rete è in `scarica_*` e `raccogli`. Va lanciato dopo `desk macro`.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from statistics import pstdev
from typing import Any, Callable

from . import agente_fx as fx
from . import macro_sensori as ms
from .config import Config
from .conto_ue import arricchisci

MATERIE = {
    "GC=F": {"nome": "oro", "unita": "$/oncia", "cftc": "088691"},
    "SI=F": {"nome": "argento", "unita": "$/oncia", "cftc": "084691"},
    "CL=F": {"nome": "petrolio WTI", "unita": "$/barile", "cftc": "067651"},
    "BZ=F": {"nome": "petrolio Brent", "unita": "$/barile", "cftc": None},
    "NG=F": {"nome": "gas naturale USA", "unita": "$/MMBtu", "cftc": "023651"},
    "HG=F": {"nome": "rame", "unita": "$/libbra", "cftc": "085692"},
}
CFTC_DISAGGREGATO = ("https://publicreporting.cftc.gov/resource/72hh-3qpy.json?cftc_contract_market_code={codice}"
                     "&$order=report_date_as_yyyy_mm_dd%20DESC&$limit={n}")
TASSI = {"DGS2": "Treasury 2 anni", "DGS10": "Treasury 10 anni", "DGS30": "Treasury 30 anni",
         "DFII10": "Tasso reale 10 anni", "T10YIE": "Inflazione attesa 10 anni"}

PREDEFINITI: dict[str, Any] = {
    "giorni_storia": 1900,            # 5 anni per i percentili dei rapporti
    "settimane_cftc": 156,
    "percentile_affollato": 90,
    "percentile_rapporto": 95,
    "soglia_curva_60g_pp": 0.25,
    "stop_deviazioni_mensili": 1.5,
    "obiettivo_volte_stop": 2.0,
    "orizzonte_giorni": 60,
    "perdita_max_idea_eur": None,  # solo dalla configurazione privata: vedi agente_fx
}


def parametri(config: Config) -> dict[str, Any]:
    from .conto_ue import parametri as conto

    c = conto(config)
    if c:  # cambio euro/dollaro dall'ultimo `desk fx` (gira prima nel workflow), per i future in dollari
        try:
            usd = (json.loads((config.cartella_dati / "fx" / "ultimo.json").read_text(encoding="utf-8"))
                   .get("coppie") or {}).get("USD") or {}
            c["eurusd"] = usd.get("valore")
        except (OSError, ValueError):
            c["eurusd"] = None
    return {**PREDEFINITI, **(config.dati.get("agente_materie") or {}), "conto_ue": c}


# ---------------------------------------------------------------- calcoli

def _ordinata(serie: dict[date, float]) -> list[tuple[date, float]]:
    return sorted((g, v) for g, v in (serie or {}).items() if v is not None)


def stato(serie: dict[date, float]) -> dict | None:
    """Come per i cambi, più media a 200 sedute e momento 12-1 mesi (rendimento da 252 a 21 sedute fa)."""
    st = fx.stato_cambio({g: v for g, v in serie.items() if v and v > 0})
    if not st:
        return None
    s = [v for _, v in _ordinata(serie) if v > 0]
    st["sopra_media_200"] = None if len(s) < 200 else s[-1] > sum(s[-200:]) / 200
    st["momento_12_1"] = None if len(s) < 253 else round(100 * (s[-22] / s[-253] - 1), 1)
    return st


def posizionamento_cftc(righe: list[dict], p: dict) -> dict | None:
    """Righe Socrata del Disaggregated: netto dei managed money in % dell'OI, percentile su 3 anni."""
    settimane = {}
    for r in righe or []:
        try:
            g = date.fromisoformat(str(r["report_date_as_yyyy_mm_dd"])[:10])
            oi = float(r["open_interest_all"])
            netto = float(r["m_money_positions_long_all"]) - float(r["m_money_positions_short_all"])
        except (KeyError, ValueError, TypeError):
            continue
        if oi > 0:
            settimane[g] = {"giorno": g.isoformat(), "oi": oi, "leva_netto": netto, "gestori_netto": 0.0,
                            "leva_pct_oi": round(100 * netto / oi, 1)}
    pos = fx.posizionamento([settimane[g] for g in sorted(settimane)], p)
    if pos:
        pos.pop("gestori_netto", None)
    return pos


def rapporto(a: dict[date, float], b: dict[date, float], anni: int = 5) -> dict | None:
    giorni = sorted(set(a) & set(b))
    if len(giorni) < 60:
        return None
    serie = [(g, a[g] / b[g]) for g in giorni if b[g]]
    ultimo_g, ultimo = serie[-1]
    storia = [v for g, v in serie if g > ultimo_g - timedelta(days=365 * anni)]
    return {"data": ultimo_g.isoformat(), "valore": round(ultimo, 4), "percentile": fx.percentile(storia, ultimo),
            "anni": anni, "var_60g": round(100 * (ultimo / serie[-61][1] - 1), 1) if len(serie) > 61 else None,
            "storia": [[g.isoformat(), round(v, 4)] for g, v in serie[::-5][::-1][-260:]]}


def legame(prezzo: dict[date, float], tasso: dict[date, float], sedute: int = 60) -> dict | None:
    """Beta e correlazione tra rendimenti % del prezzo e variazioni del tasso (pp), giorni comuni, ultime N sedute."""
    giorni = sorted(set(prezzo) & set(tasso))[-(sedute + 1):]
    if len(giorni) < 30:
        return None
    r = [100 * (prezzo[giorni[i]] / prezzo[giorni[i - 1]] - 1) for i in range(1, len(giorni))]
    t = [tasso[giorni[i]] - tasso[giorni[i - 1]] for i in range(1, len(giorni))]
    mr, mt = sum(r) / len(r), sum(t) / len(t)
    cov = sum((x - mr) * (y - mt) for x, y in zip(r, t)) / len(r)
    vr, vt = pstdev(r), pstdev(t)
    if vt < 0.005 or vr < 1e-6:  # tasso fermo (o solo rumore di arrotondamento): nessun legame misurabile
        return None
    return {"sedute": len(r), "correlazione": round(cov / (vr * vt), 2),
            "beta_pct_per_10pb": round(cov / vt ** 2 * 0.10, 2)}


def curva(tassi: dict[str, dict[date, float]], lungo: str, breve: str) -> dict | None:
    a, b = tassi.get(lungo) or {}, tassi.get(breve) or {}
    giorni = sorted(set(a) & set(b))
    if len(giorni) < 70:
        return None
    s = [(g, round(a[g] - b[g], 3)) for g in giorni]
    var = [s[i][1] - s[i - 1][1] for i in range(len(s) - 63, len(s))]
    return {"data": s[-1][0].isoformat(), "valore": s[-1][1], "var_20g": round(s[-1][1] - s[-21][1], 3),
            "var_60g": round(s[-1][1] - s[-61][1], 3), "vol_mensile_pp": round(pstdev(var) * math.sqrt(21), 3),
            "storia": [[g.isoformat(), v] for g, v in s[::-5][::-1][-104:]]}


def _idea(oggi: date, chiave: str, nome: str, ticker: str, verso: int, tipo: str, valore: float, dev_pct: float,
          motivi: list[str], p: dict, unita: str = "%") -> dict:
    """Ingresso all'ultimo valore; per i prezzi stop in %, per le curve («pp») stop in punti."""
    lato = "long" if verso > 0 else "short"
    if unita == "pp":
        dist = round(p["stop_deviazioni_mensili"] * dev_pct, 2)
        stop, obiettivo = valore - verso * dist, valore + verso * p["obiettivo_volte_stop"] * dist
        stop_pct = None
    else:
        stop_pct = round(p["stop_deviazioni_mensili"] * dev_pct, 2)
        stop = valore * (1 - verso * stop_pct / 100)
        obiettivo = valore * (1 + verso * p["obiettivo_volte_stop"] * stop_pct / 100)
        dist = None
    cifre = 3 if unita == "pp" else 4 if valore < 10 else 2
    pr = {}
    if unita != "pp":
        from .prob_barriere import probabilita

        pr = probabilita(valore, stop, obiettivo, dev_pct * math.sqrt(12), round(p["orizzonte_giorni"] * 252 / 365)) or {}
    return {"p_obiettivo": pr.get("p_obiettivo"), "p_successo": pr.get("p_successo"),
            "vol_pct": None if unita == "pp" else round(dev_pct * math.sqrt(12), 2),
            "sedute": round(p["orizzonte_giorni"] * 252 / 365),
            "id": f"{oggi.isoformat()}-materie-{chiave}-{lato}", "chiave": chiave, "nome": nome, "ticker": ticker,
            "tipo": tipo, "lato": lato, "unita": unita, "ingresso": round(valore, cifre), "stop": round(stop, cifre),
            "obiettivo": round(obiettivo, cifre), "stop_pct": stop_pct, "stop_pp": dist,
            "scadenza": (oggi + timedelta(days=p["orizzonte_giorni"])).isoformat(),
            "nozionale_eur": fx.nozionale(p["perdita_max_idea_eur"], stop_pct),
            "motivi": motivi,
            "invalidazione": f"chiusura {'sotto' if verso > 0 else 'sopra'} {fx._num(stop, cifre)}"
                             f"{' pp' if unita == 'pp' else ''} o scadenza senza obiettivo"}


def idee(oggi: date, materie: dict[str, dict], rapporti: dict[str, dict | None], curve: dict[str, dict | None],
         p: dict) -> list[dict]:
    uscita = []
    soglia = p["percentile_affollato"]
    for t, m in materie.items():
        mom, sopra = m.get("momento_12_1"), m.get("sopra_media_200")
        if mom is None or sopra is None:
            continue
        tend = 1 if mom > 0 and sopra else -1 if mom < 0 and not sopra else 0
        pos = m.get("cftc") or {}
        folla = {"lungo": 1, "corto": -1}.get(pos.get("affollato"), 0)
        dev = m["vol_3m"] / math.sqrt(12)
        if tend and folla != tend:
            motivi = [f"momento 12-1 mesi {fx._pct(mom)}", f"prezzo {'sopra' if sopra else 'sotto'} la media a 200 sedute"]
            if pos:
                motivi.append(f"managed money al {pos['percentile']}° percentile (non affollato da questa parte)")
            uscita.append(_idea(oggi, t.split("=")[0].lower(), m["nome"], t, tend, "tendenza", m["valore"], dev,
                                motivi, p))
        elif folla and folla == tend and fx._segno(m["var_20g"]) == -tend:
            motivi = [f"managed money {pos['affollato']} al {pos['percentile']}° percentile su {pos['settimane']} settimane",
                      f"{m['nome']} {fx._pct(m['var_20g'])} nelle ultime 20 sedute, contro la tendenza"]
            uscita.append(_idea(oggi, t.split("=")[0].lower(), m["nome"], t, -tend, "inversione", m["valore"], dev,
                                motivi, p))
    r = rapporti.get("ORO_ARGENTO")
    if r and (r["percentile"] >= p["percentile_rapporto"] or r["percentile"] <= 100 - p["percentile_rapporto"]):
        verso = -1 if r["percentile"] >= p["percentile_rapporto"] else 1
        dev = max(materie.get("GC=F", {}).get("vol_3m") or 0, materie.get("SI=F", {}).get("vol_3m") or 0) / math.sqrt(12)
        if dev:
            uscita.append(_idea(oggi, "oro-argento", "rapporto oro/argento", "GC=F/SI=F", verso, "rapporto estremo",
                                r["valore"], dev, [f"oro/argento {fx._num(r['valore'])} al {r['percentile']}° percentile "
                                                   f"su {r['anni']} anni", "si gioca il ritorno verso la media: "
                                                   f"{'argento contro oro' if verso < 0 else 'oro contro argento'}"], p))
    c = curve.get("USA_10_2")
    if c and abs(c["var_60g"]) >= p["soglia_curva_60g_pp"] and c.get("vol_mensile_pp"):
        verso = 1 if c["var_60g"] > 0 else -1
        uscita.append(_idea(oggi, "curva-10-2", "curva USA 10-2", "ZN/ZT (o IEF/SHY)", verso,
                            "curva", c["valore"], c["vol_mensile_pp"],
                            [f"10-2 {fx._pp(c['var_60g'])} in 60 sedute", "irripidimento" if verso > 0 else "appiattimento"],
                            p, unita="pp"))
    return uscita


def componi(oggi: date, prezzi: dict[str, dict[date, float]], cftc: dict[str, list[dict]],
            tassi: dict[str, dict[date, float]], p: dict, fonti_tassi: dict | None = None,
            errori: dict | None = None) -> dict:
    """Tutto il quadro da dati già scaricati: funzione pura, la provano i test."""
    materie = {}
    for t, info in MATERIE.items():
        info = {k: v for k, v in info.items() if k != "cftc"}
        st = stato(prezzi.get(t) or {})
        if not st:
            continue
        materie[t] = {"ticker": t, **info, **st, "cftc": posizionamento_cftc(cftc.get(t) or [], p)}
    rapporti = {"ORO_ARGENTO": rapporto(prezzi.get("GC=F") or {}, prezzi.get("SI=F") or {}),
                "RAME_ORO": rapporto(prezzi.get("HG=F") or {}, prezzi.get("GC=F") or {})}
    curve_ = {"USA_10_2": curva(tassi, "DGS10", "DGS2"), "USA_30_10": curva(tassi, "DGS30", "DGS10")}
    livelli = {}
    for c, nome in TASSI.items():
        s = tassi.get(c) or {}
        u = ms._ultimo(s)
        if u:
            livelli[c] = {"nome": nome, "data": u[0].isoformat(), "valore": round(u[1], 3),
                          "var_20g": ms.variazione(s, 28), "fonte": (fonti_tassi or {}).get(c, "FRED")}
    legami = {"oro_tasso_reale": legame(prezzi.get("GC=F") or {}, tassi.get("DFII10") or {}),
              "petrolio_inflazione_attesa": legame(prezzi.get("CL=F") or {}, tassi.get("T10YIE") or {})}
    return {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "materie": materie, "rapporti": {k: v for k, v in rapporti.items() if v},
            "curve": {k: v for k, v in curve_.items() if v}, "tassi": livelli,
            "legami": {k: v for k, v in legami.items() if v},
            "idee": prova_caso(arricchisci(idee(oggi, materie, rapporti, curve_, p), p.get("conto_ue"),
                                           p["perdita_max_idea_eur"], (p.get("conto_ue") or {}).get("eurusd"), None,
                                           p["orizzonte_giorni"]), p),
            "parametri": fx.parametri_pubblici(p, ("stop_deviazioni_mensili", "obiettivo_volte_stop",
                                                   "perdita_max_idea_eur", "percentile_affollato", "percentile_rapporto")),
            "errori": errori or {}}


# ---------------------------------------------------------------- testo

def _v(x, unita="") -> str:
    return "n.d." if x is None else fx._num(x, 4 if abs(x) < 10 else 2) + unita


def prova_caso(lista: list[dict], p: dict, pagella: dict | None = None) -> list[dict]:
    """Regola (g) sulle idee materie: future (o lo strumento del conto UE); il roll non è misurato, carry nullo."""
    from .prova_caso_macro import applica
    return applica(lista, "materie (regole)", "future", lambda i: None, p.get("prova_caso"), pagella)


def righe_brief(a: dict) -> list[str]:
    """Al massimo 2 righe per la sezione Macro del brief."""
    r, m = [], a["materie"]
    pezzi = [f"{x['nome']} {_v(x['valore'])} ({fx._pct(x['var_20g'])} in 20 s.)"
             for t, x in m.items() if t in ("GC=F", "CL=F", "HG=F")]
    oa = a["rapporti"].get("ORO_ARGENTO")
    if oa:
        pezzi.append(f"oro/argento {fx._num(oa['valore'], 1)} ({oa['percentile']}° pct a 5 anni)")
    c = a["curve"].get("USA_10_2")
    if c:
        pezzi.append(f"curva 10-2 USA {fx._pp(c['valore'])} ({fx._pp(c['var_60g'])} in 60 s.)")
    if pezzi:
        r.append("**Materie prime e tassi**: " + "; ".join(pezzi) + ".")
    from .prova_caso_macro import breve
    if a["idee"]:
        r.append("**Idee materie e tassi** (da vagliare): " + "; ".join(
            f"{i['nome']} {i['lato']} ({i['tipo']}, stop {fx._num(i['stop'], 3 if i['unita'] == 'pp' else 2)}"
            f"{' pp' if i['unita'] == 'pp' else ''}{fx.breve_ue(i)}{breve(i)})" for i in a["idee"][:3]) + ".")
    return r


def in_markdown(a: dict) -> str:
    r = [f"# Materie prime e tassi del {a['data']}", "",
         "Numeri dal codice (`desk materie`): futures continui Yahoo, CFTC Disaggregated (managed money), Treasury e "
         "tassi reali da FRED o dai ricambi ufficiali. Le idee sono regole fisse da vagliare: le probabilità le mette "
         "l'analista materie prime e tassi.", "", "## Per il brief", ""]
    r += [f"- {x}" for x in righe_brief(a)] or ["- Nessun dato oggi."]
    r += ["", "## Materie prime", "", "| Materia | Data | Prezzo | 20 sedute | 60 sedute | Momento 12-1 | Sopra media 200 | "
          "Range 1 anno | Vol 3m | Managed money | Percentile |", "|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|"]
    for x in a["materie"].values():
        pos = x.get("cftc") or {}
        r.append(f"| {x['nome']} | {x['data']} | {_v(x['valore'])} {x['unita']} | {fx._pct(x['var_20g'])} | "
                 f"{fx._pct(x['var_60g'])} | {fx._pct(x['momento_12_1'])} | "
                 f"{'n.d.' if x['sopra_media_200'] is None else 'sì' if x['sopra_media_200'] else 'no'} | "
                 f"{_v(x['min_1a'])}–{_v(x['max_1a'])} ({x['pos_range_pct']}%) | {fx._num(x['vol_3m'], 1)}% | "
                 f"{fx._num(pos.get('leva_pct_oi'), 1) + '%' if pos else 'n.d.'} | "
                 f"{str(pos['percentile']) + '°' + (' affollato ' + pos['affollato'] if pos.get('affollato') else '') if pos else 'n.d.'} |")
    r += ["", "## Rapporti e legami", ""]
    for k, nome in (("ORO_ARGENTO", "Oro/argento"), ("RAME_ORO", "Rame/oro")):
        x = a["rapporti"].get(k)
        if x:
            r.append(f"- **{nome}**: {fx._num(x['valore'], 4 if x['valore'] < 1 else 1)} al {x['data']}, {x['percentile']}° "
                     f"percentile su {x['anni']} anni ({fx._pct(x['var_60g'])} in 60 sedute).")
    for k, nome in (("oro_tasso_reale", "Oro e tasso reale 10 anni"), ("petrolio_inflazione_attesa",
                                                                      "Petrolio WTI e inflazione attesa 10 anni")):
        x = a["legami"].get(k)
        if x:
            r.append(f"- **{nome}**: correlazione {fx._num(x['correlazione'])} su {x['sedute']} sedute; +10 pb sul "
                     f"tasso ≈ {fx._pct(x['beta_pct_per_10pb'])} sul prezzo.")
    r += ["", "## Tassi e curve USA", "", "| Serie | Fonte | Data | Valore | 20 giorni |", "|---|---|---|---:|---:|"]
    for x in a["tassi"].values():
        r.append(f"| {x['nome']} | {x['fonte']} | {x['data']} | {fx._num(x['valore'])}% | {fx._pp(x['var_20g'])} |")
    for k, nome in (("USA_10_2", "Inclinazione 10-2"), ("USA_30_10", "Inclinazione 30-10")):
        x = a["curve"].get(k)
        if x:
            r.append(f"| {nome} | calcolata | {x['data']} | {fx._pp(x['valore'])} | {fx._pp(x['var_20g'])} |")
    r += ["", "## Idee a regole (da vagliare)", ""]
    for i in a["idee"]:
        pp = i["unita"] == "pp"
        dist = f"{fx._num(i['stop_pp'], 2)} pp" if pp else f"{fx._num(i['stop_pct'])}%"
        r.append(f"- **{i['nome']} {i['lato']}** ({i['tipo']}, {i['ticker']}): ingresso {fx._num(i['ingresso'], 3 if pp else 2)}, "
                 f"stop {fx._num(i['stop'], 3 if pp else 2)} (distanza {dist}), obiettivo {fx._num(i['obiettivo'], 3 if pp else 2)}, "
                 f"entro il {i['scadenza']}"
                 + (f"; nozionale per perdere al massimo {a['parametri']['perdita_max_idea_eur']} € allo stop: "
                    f"{fx._migliaia(i['nozionale_eur'])} €" if i.get("nozionale_eur")
                    and a["parametri"].get("perdita_max_idea_eur") else f"; perdita allo stop {dist}"
                    + ("" if pp else " del nozionale"))
                 + (f"; obiettivo toccato entro la scadenza per caso {fx._num(100 * i['p_obiettivo'], 0)}%, chiusa in "
                    f"guadagno {fx._num(100 * i['p_successo'], 0)}%" if i.get("p_obiettivo") is not None else "")
                 + f". Perché: {'; '.join(i['motivi'])}. Invalidazione: {i['invalidazione']}." + fx.riga_ue(i)
                 + fx.riga_prova(i))
    if not a["idee"]:
        r.append("- Nessuna idea passa le regole oggi.")
    if a["errori"]:
        r += ["", "## Fonti non disponibili oggi"] + [f"- {k}: {v}" for k, v in a["errori"].items()]
    return "\n".join(r) + "\n"


# ---------------------------------------------------------------- rete e file

def scarica_cftc(p: dict, http: Callable[[str], str] = ms._http) -> tuple[dict, dict]:
    dati, errori = {}, {}
    for t, info in MATERIE.items():
        if not info["cftc"]:
            continue
        try:
            dati[t] = json.loads(http(CFTC_DISAGGREGATO.format(codice=info["cftc"], n=p["settimane_cftc"])))
        except Exception as e:  # noqa: BLE001
            errori[f"CFTC {info['nome']}"] = f"{type(e).__name__}: {e}"[:200]
    return dati, errori


def raccogli(config: Config, oggi: date | None = None, scrivi: bool = True,
             http: Callable[[str], str] = ms._http, prezzi: dict | None = None) -> dict:
    from .ricambi_fred import scarica_con_ricambi

    oggi = oggi or date.today()
    p = parametri(config)
    errori: dict[str, str] = {}
    inizio = oggi - timedelta(days=p["giorni_storia"])
    if prezzi is None:
        try:
            from .pagella_sensori import prezzi_yahoo
            prezzi = prezzi_yahoo(list(MATERIE), inizio)
        except Exception as e:  # noqa: BLE001
            prezzi, errori["prezzi Yahoo"] = {}, f"{type(e).__name__}: {e}"[:200]
    for t in MATERIE:
        if not prezzi.get(t):
            errori.setdefault(f"prezzo {t}", "nessuna quotazione")
    cftc, err_cftc = scarica_cftc(p, http)
    errori.update(err_cftc)
    tassi, err_tassi, fonti = scarica_con_ricambi(list(TASSI), oggi - timedelta(days=400), http, oggi)
    errori.update(err_tassi)
    esito = componi(oggi, prezzi, cftc, tassi, p, fonti, errori)
    if scrivi:
        dest = config.cartella_dati / "materie"
        dest.mkdir(parents=True, exist_ok=True)
        testo = json.dumps(esito, ensure_ascii=False, indent=1)
        (dest / f"{oggi.isoformat()}.json").write_text(testo, encoding="utf-8")
        (dest / "ultimo.json").write_text(testo, encoding="utf-8")
        (dest / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito
