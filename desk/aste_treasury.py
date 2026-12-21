"""B-173. Sensore delle aste dei Treasury USA (TreasuryDirect, gratuito, JSON; Fiscal Data di riserva).

Per ogni scadenza nominale (2, 3, 5, 7, 10, 20, 30 anni) l'ultima asta si confronta con le 12 precedenti della stessa
scadenza: rapporto domanda/offerta (bid-to-cover), quota presa dagli indiretti (di solito investitori esteri e banche
centrali), quota rimasta ai primary dealer (obbligati a comprare: alta = domanda debole) e dispersione tra rendimento
massimo e mediano in punti base. La «coda» vera (rendimento massimo contro il when-issued) non ha una fonte gratuita:
la dispersione la sostituisce in parte (dichiarato). Un'asta è «debole» quando bid-to-cover o quota dei dealer sono
oltre 1,5 deviazioni dalla loro storia nel verso sbagliato; va nel brief solo se è degli ultimi 7 giorni.

Gira nel repo pubblico con il motore del mattino (il container non raggiunge treasurydirect.gov).
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Callable

URL_TD = "https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&type={tipo}&days={giorni}"
URL = ("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
       "?filter=auction_date:gte:{dal},security_type:eq:{tipo}&page[size]=10000&sort=auction_date")
# I due formati dei dati del Tesoro: TreasuryDirect (camelCase) e Fiscal Data (snake_case)
ALIAS = {"securityTerm": "security_term", "originalSecurityTerm": "original_security_term",
         "auctionDate": "auction_date", "highYield": "high_yield", "averageMedianYield": "avg_med_yield",
         "bidToCoverRatio": "bid_to_cover_ratio", "indirectBidderAccepted": "indirect_bidder_accepted",
         "primaryDealerAccepted": "primary_dealer_accepted", "totalAccepted": "total_accepted",
         "inflationIndexSecurity": "inflation_index_security", "floatingRate": "floating_rate", "cusip": "cusip"}


# Formato TreasuryDirect di dicembre 2026: niente auctionDate né totali per categoria, che si ricostruiscono
RICAMBI = {"auctionDate": ("competitiveAuctionCloseDate", "noncompetitiveAuctionCloseDate"),
           "averageMedianYield": ("medianYield",), "inflationIndexSecurity": ("inflationProtected",),
           "totalAccepted": ("totalParAwardedInsideOfOfferingAmount",)}
SOMME = {"indirectBidderAccepted": ("indirectBiddersCompetitiveParAwarded", "indirectBiddersNoncompetitiveParAwarded"),
         "primaryDealerAccepted": ("primaryDealersCompetitiveParAwarded", "primaryDealersNoncompetitiveParAwarded")}


def _vuoto(x) -> bool:
    return x is None or str(x).strip() in ("", "null")


def _normalizza(r: dict) -> dict:
    out = {k: r.get(k, r.get(v)) for k, v in ALIAS.items()}
    for k, alt in RICAMBI.items():
        if _vuoto(out.get(k)):
            out[k] = next((r[a] for a in alt if not _vuoto(r.get(a))), out.get(k))
    for k, parti in SOMME.items():
        if _vuoto(out.get(k)) and not _vuoto(r.get(parti[0])):
            out[k] = sum(_num(r.get(p)) or 0.0 for p in parti)
    return out
TIPI = ("Note", "Bond")
SCADENZE = ("2-Year", "3-Year", "5-Year", "7-Year", "10-Year", "20-Year", "30-Year")
STORIA = 12
SOGLIA = 1.5
GIORNI_BRIEF = 7
GIORNI_INDIETRO = 21  # c'è un'asta nominale quasi ogni settimana: oltre 3 settimane senza aste la fonte è indietro
CAMPI = ("highYield", "averageMedianYield", "bidToCoverRatio", "indirectBidderAccepted", "primaryDealerAccepted",
         "totalAccepted")
CARTELLA = Path("aste")


def _num(x) -> float | None:
    try:
        v = float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def leggi(righe: list[dict]) -> list[dict]:
    """Aste nominali (niente TIPS né FRN) con i campi che servono; le righe incomplete si saltano."""
    out = []
    for r in map(_normalizza, righe):
        if str(r.get("inflationIndexSecurity", "No")).lower() == "yes" or str(r.get("floatingRate")).lower() == "yes":
            continue
        # riaperture: conta il termine originale; Fiscal Data scrive "null" per i campi vuoti
        termine = _termine(r)
        tot = _num(r.get("totalAccepted"))
        campi = {k: _num(r.get(k)) for k in ("highYield", "averageMedianYield", "bidToCoverRatio",
                                               "indirectBidderAccepted", "primaryDealerAccepted")}
        if termine not in SCADENZE or not tot or any(v is None for v in campi.values()) or not r.get("auctionDate"):
            continue
        out.append({"termine": termine, "data": str(r["auctionDate"])[:10], "cusip": r.get("cusip"),
                    "rendimento": campi["highYield"], "bid_to_cover": campi["bidToCoverRatio"],
                    "quota_indiretti": campi["indirectBidderAccepted"] / tot,
                    "quota_dealer": campi["primaryDealerAccepted"] / tot,
                    "dispersione_pb": 100 * (campi["highYield"] - campi["averageMedianYield"])})
    return sorted({(a["termine"], a["data"]): a for a in out}.values(), key=lambda a: (a["termine"], a["data"]))


def _termine(r: dict) -> str:
    return next((str(x).strip() for x in (r.get("originalSecurityTerm"), r.get("securityTerm"))
                 if x and str(x).strip() not in ("", "null")), "")


def diagnosi(righe: list[dict], aste: list[dict], oggi: date) -> dict:
    """Perché mancano le aste recenti: fonte indietro (nessuna riga dopo l'ultima valida) o righe scartate."""
    norm = [r for r in map(_normalizza, righe) if r.get("auctionDate")
            and str(r.get("inflationIndexSecurity", "No")).lower() != "yes" and str(r.get("floatingRate")).lower() != "yes"]
    ultima_valida = max((a["data"] for a in aste), default=None)
    date_scaricate = [str(r["auctionDate"])[:10] for r in norm]
    validi = {(a["termine"], a["data"]) for a in aste}
    scartate = []
    for r in norm:
        d, t = str(r["auctionDate"])[:10], _termine(r)
        if t in SCADENZE and (t, d) not in validi and d <= oggi.isoformat() and (ultima_valida is None or d > ultima_valida):
            scartate.append({"data": d, "termine": t, "manca": [k for k in CAMPI if _num(r.get(k)) is None]})
    return {"ultima_data_scaricata": max(date_scaricate, default=None), "ultima_asta_valida": ultima_valida,
            "scartate_recenti": sorted(scartate, key=lambda x: (x["data"], x["termine"]))}


def _z(x: float, storia: list[float]) -> float | None:
    if len(storia) < 6:
        return None
    m = sum(storia) / len(storia)
    dev = math.sqrt(sum((v - m) ** 2 for v in storia) / (len(storia) - 1))
    return (x - m) / dev if dev else None


def _zz(v: float | None) -> str:
    return "n.d." if v is None else f"{v:+.1f}"


def valuta(aste: list[dict], oggi: date) -> dict:
    scadenze, brief = {}, []
    for termine in SCADENZE:
        serie = [a for a in aste if a["termine"] == termine and a["data"] <= oggi.isoformat()]
        if not serie:
            continue
        ultima, prima = serie[-1], serie[-STORIA - 1:-1]
        z = {f"z_{k}": _z(ultima[k], [a[k] for a in prima])
             for k in ("bid_to_cover", "quota_indiretti", "quota_dealer", "dispersione_pb")}
        debole = ((z["z_bid_to_cover"] is not None and z["z_bid_to_cover"] < -SOGLIA)
                  or (z["z_quota_dealer"] is not None and z["z_quota_dealer"] > SOGLIA))
        forte = ((z["z_bid_to_cover"] or 0) > SOGLIA and (z["z_quota_dealer"] or 0) < -SOGLIA)
        giudizio = "debole" if debole else "forte" if forte else "normale" if z["z_bid_to_cover"] is not None \
            else "storia corta"
        scadenze[termine] = {**ultima, **{k: (round(v, 2) if v is not None else None) for k, v in z.items()},
                             "giudizio": giudizio, "aste_in_storia": len(prima)}
        eta = (oggi - date.fromisoformat(ultima["data"])).days
        if giudizio in ("debole", "forte") and 0 <= eta <= GIORNI_BRIEF:
            brief.append(f"Asta Treasury {termine} del {ultima['data']} {giudizio}: bid-to-cover "
                         f"{ultima['bid_to_cover']:.2f} (z {_zz(z['z_bid_to_cover'])}), dealer "
                         f"{ultima['quota_dealer']:.0%} (z {_zz(z['z_quota_dealer'])}), rendimento "
                         f"{ultima['rendimento']:.3f}% (Tesoro USA).")
    return {"data": oggi.isoformat(), "fonte": "Tesoro USA (Fiscal Data, auctions_query), aste nominali", "scadenze": scadenze,
            "per_il_brief": brief, "nota": "Coda contro il when-issued non disponibile gratis: si usa la "
                                           "dispersione tra rendimento massimo e mediano."}


def in_markdown(q: dict) -> str:
    righe = [f"# Aste dei Treasury · {q['data']}", "", q["nota"], "",
             "| Scadenza | Data | Rendimento | Bid-to-cover (z) | Indiretti (z) | Dealer (z) | Giudizio |",
             "|---|---|---:|---:|---:|---:|---|"]
    zz = _zz
    for t, v in q["scadenze"].items():
        righe.append(f"| {t} | {v['data']} | {v['rendimento']:.3f}% | {v['bid_to_cover']:.2f} ({zz(v['z_bid_to_cover'])})"
                     f" | {v['quota_indiretti']:.0%} ({zz(v['z_quota_indiretti'])}) | {v['quota_dealer']:.0%} "
                     f"({zz(v['z_quota_dealer'])}) | {v['giudizio']} |")
    if q.get("fonte_indietro"):
        c = q.get("controllo", {})
        righe += ["", f"**Fonte indietro**: ultima asta valida del {c.get('ultima_asta_valida')}, ultima riga scaricata "
                      f"del {c.get('ultima_data_scaricata')}, righe recenti scartate: {len(c.get('scartate_recenti', []))}."
                      " Niente righe nel brief finché la fonte non si aggiorna."]
    righe += ["", "## Per il brief", *(f"- {r}" for r in q["per_il_brief"] or ["Nessuna asta fuori dal solito."])]
    return "\n".join(righe) + "\n"


def scrivi(q: dict, cartella: Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "ultimo.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    (cartella / f"{q['data']}.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    (cartella / "ultimo.md").write_text(in_markdown(q), encoding="utf-8")


def _http(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "desk-calcolo (github.com/Sbirrondi/desk-calcolo)"}),
                 timeout=60) as r:
        return r.read(20_000_000)


def _scarica(url: str, http: Callable[[str], bytes]) -> list[dict]:
    righe = []
    for tipo in TIPI:
        dati = json.loads(http(url.format(tipo=tipo)).decode("utf-8"))
        righe += dati if isinstance(dati, list) else (dati.get("securityList") or dati.get("data") or [])
    return righe


def unisci(gruppi: list[list[dict]]) -> list[dict]:
    """Aste di più fonti: per la stessa scadenza e data vince la fonte che viene prima."""
    tutte: dict = {}
    for aste in gruppi:
        for a in aste:
            tutte.setdefault((a["termine"], a["data"]), a)
    return sorted(tutte.values(), key=lambda a: (a["termine"], a["data"]))


def raccogli(config, http: Callable[[str], bytes] | None = None, oggi: date | None = None) -> dict:
    """TreasuryDirect (fresco, ma solo ~60 giorni) più la storia di Fiscal Data (3 anni, fermo dal 21/10/2026).
    Per la stessa asta vince TreasuryDirect."""
    oggi, http = oggi or date.today(), http or _http
    dal = oggi.replace(year=oggi.year - 3)  # 3 anni: almeno 12 aste per ogni scadenza
    fonti = [("TreasuryDirect", URL_TD.replace("{giorni}", str((oggi - dal).days))),
             ("Fiscal Data", URL.replace("{dal}", dal.isoformat()))]
    righe, gruppi, usate, errori = [], [], [], {}
    for nome, url in fonti:
        try:
            r = _scarica(url, http)
        except Exception as exc:  # noqa: BLE001 - l'altra fonte basta
            errori[nome] = str(exc)[:200]
            continue
        a = leggi(r)
        righe += r
        if a:
            gruppi.append(a)
            usate.append(nome)
        else:
            errori[nome] = f"{len(r)} righe, nessuna asta valida"
    if not usate and not righe:
        raise ValueError(f"aste: nessuna fonte risponde ({errori})")
    aste, fonte = unisci(gruppi), " + ".join(usate) or "nessuna"
    q = valuta(aste, oggi)
    q["fonte"] = f"Tesoro USA ({fonte}), aste nominali"
    q["controllo"] = {"fonte_usata": fonte, "errori_fonti": errori, "righe_scaricate": len(righe), "aste_valide": len(aste),
                      "campi_prima_riga": sorted(righe[0])[:40] if righe else [], **diagnosi(righe, aste, oggi)}
    uv = q["controllo"]["ultima_asta_valida"]
    q["fonte_indietro"] = uv is None or (oggi - date.fromisoformat(uv)).days > GIORNI_INDIETRO
    if righe and not aste:
        raise ValueError(f"aste: {len(righe)} righe ma nessuna valida; campi {sorted(righe[0])[:20]}")
    scrivi(q, config.cartella_dati / CARTELLA)
    return q
