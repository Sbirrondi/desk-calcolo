"""B-072. Lente sui settori: forza relativa, rotazione, ampiezza e dispersione di 14 settori (USA ed Europa).

Generalizza la lente sulla salute (B-051). Ogni settore ha un ETF USA confrontato con SPY e, dove c'è, un ETF europeo
in euro confrontato con lo STOXX 600. La forza relativa è un rapporto nella stessa valuta: il cambio non la sposta.
La resa assoluta dell'ETF USA è riportata anche in euro, con il cambio della stessa seduta.

La rotazione segue l'idea dei grafici a quadranti (RRG): il rapporto ETF/riferimento diviso per la sua media
(«forza», 100 = in linea) e la variazione di quella forza a 10 sedute («slancio», 100 = ferma). Quattro quadranti:
Guida (forte e in salita), Indebolimento (forte ma in calo), Ritardo (debole e in calo), Miglioramento (debole ma in
salita). Ogni misura usa solo chiusure fino alla seduta letta: nessun dato del futuro.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date

import numpy as np
import pandas as pd

from .config import Config

QUADRANTI = {(True, True): "Guida", (True, False): "Indebolimento",
             (False, False): "Ritardo", (False, True): "Miglioramento"}


FILE_ELENCO = "config/settori.yaml"  # solo nel repo pubblico: copia della chiave `settori` di config/desk.yaml (B-270)


def impostazioni(config: Config) -> dict:
    imp = dict(config.dati.get("settori") or {})
    if not imp and (config.radice / FILE_ELENCO).is_file():
        from .config import leggi_yaml
        imp = dict(leggi_yaml((config.radice / FILE_ELENCO).read_text(encoding="utf-8")) or {})
    imp.setdefault("riferimenti", {"usa": "SPY", "europa": "^STOXX"})
    imp.setdefault("cambio_usd", "EURUSD=X")
    imp.setdefault("finestre", [20, 60, 120])
    imp.setdefault("rrg", {})
    imp["rrg"] = {"media": 50, "momento": 10, "passo": 5, "punti": 8, **imp["rrg"]}
    imp.setdefault("elenco", [])
    return imp


def slug(nome: str) -> str:
    s = nome.lower().translate(str.maketrans("àèéìòù", "aeeiou"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def simboli(imp: dict) -> list[str]:
    out = [imp["riferimenti"]["usa"], imp["riferimenti"]["europa"], imp["cambio_usd"]]
    for s in imp["elenco"]:
        out += [s.get("usa"), s.get("europa")] + list(s.get("membri") or [])
    return list(dict.fromkeys(t for t in out if t))


# ── funzioni pure ────────────────────────────────────────────────────

def pulisci(prezzi: dict) -> dict[str, pd.Series]:
    """Serie float con indice di date normalizzate, solo giorni feriali e prezzi positivi."""
    out = {}
    for t, v in (prezzi or {}).items():
        s = pd.Series(v, dtype=float).copy()
        if s.empty:
            continue
        s.index = pd.DatetimeIndex(pd.to_datetime(s.index)).tz_localize(None).normalize()
        s = s[~s.index.duplicated(keep="last")]
        s = s[np.isfinite(s) & (s > 0) & (s.index.day_of_week < 5)].sort_index()
        if not s.empty:
            out[t] = s
    return out


def rapporto(s: pd.Series, rif: pd.Series) -> pd.Series:
    """ETF/riferimento sulle sole sedute comuni."""
    a, b = s.align(rif, join="inner")
    return (a / b).dropna()


def variazione(serie: pd.Series, n: int) -> float | None:
    return float(serie.iloc[-1] / serie.iloc[-n - 1] - 1) if len(serie) > n else None


def forza_relativa(s: pd.Series, rif: pd.Series, finestre) -> dict[int, float | None]:
    r = rapporto(s, rif)
    return {int(n): variazione(r, int(n)) for n in finestre}


def quadrante(forza: float, slancio: float) -> str:
    return QUADRANTI[(forza >= 100, slancio >= 100)]


def rrg(s: pd.Series, rif: pd.Series, media: int = 50, momento: int = 10, passo: int = 5, punti: int = 8) -> dict | None:
    """Forza (rapporto su media) e slancio (forza su forza di `momento` sedute fa), con la scia degli ultimi punti."""
    r = rapporto(s, rif)
    forza = (100 * r / r.rolling(media).mean()).dropna()
    slancio = (100 * forza / forza.shift(momento)).dropna()
    if slancio.empty:
        return None
    forza = forza.loc[slancio.index]
    idx = list(range(len(slancio) - 1, -1, -passo))[:punti][::-1]
    scia = [[round(float(forza.iloc[i]), 2), round(float(slancio.iloc[i]), 2)] for i in idx]
    x, y = float(forza.iloc[-1]), float(slancio.iloc[-1])
    return {"forza": round(x, 2), "slancio": round(y, 2), "quadrante": quadrante(x, y), "scia": scia,
            "al": slancio.index[-1].date().isoformat()}


def ampiezza(membri: dict[str, pd.Series], n: int = 50) -> dict:
    """Quota dei membri sopra la media a `n` sedute (solo quelli con almeno `n` chiusure)."""
    sopra = validi = 0
    for s in membri.values():
        if len(s) >= n:
            validi += 1
            sopra += int(s.iloc[-1] > s.tail(n).mean())
    return {"quota": (sopra / validi) if validi else None, "sopra": sopra, "validi": validi}


def dispersione(membri: dict[str, pd.Series], n: int = 60) -> float | None:
    """Deviazione standard delle rese a `n` sedute tra i membri (nella valuta di ciascuno)."""
    rese = [variazione(s, n) for s in membri.values()]
    rese = [x for x in rese if x is not None]
    return float(np.std(rese)) if len(rese) >= 2 else None


def in_euro(s: pd.Series, eurusd: pd.Series) -> pd.Series:
    """Prezzo in dollari → euro con il cambio della stessa seduta (EURUSD=X = dollari per un euro)."""
    a, b = s.align(eurusd, join="inner")
    return (a / b).dropna()


def _taglia(serie: dict[str, pd.Series], fine: pd.Timestamp) -> dict[str, pd.Series]:
    return {t: s.loc[:fine] for t, s in serie.items()}


def misura_settore(sett: dict, px: dict[str, pd.Series], imp: dict) -> dict:
    fin = [int(n) for n in imp["finestre"]]
    rif_usa, rif_eu = imp["riferimenti"]["usa"], imp["riferimenti"]["europa"]
    out = {"nome": sett["nome"], "slug": slug(sett["nome"])}
    for lato, rif in (("usa", rif_usa), ("europa", rif_eu)):
        etf = sett.get(lato)
        if etf and etf in px and rif in px:
            s = px[etf]
            voce = {"etf": etf, "riferimento": rif, "al": s.index[-1].date().isoformat(),
                    "forza_relativa": forza_relativa(s, px[rif], fin),
                    "resa": {n: variazione(s, n) for n in fin},
                    "dal_massimo": float(s.iloc[-1] / s.tail(252).max() - 1) if len(s) >= 60 else None,
                    "rrg": rrg(s, px[rif], **imp["rrg"]),
                    "serie": [[d.date().isoformat(), round(float(v), 4)]
                              for d, v in rapporto(s, px[rif]).tail(260).items()]}
            if lato == "usa" and imp["cambio_usd"] in px:
                se = in_euro(s, px[imp["cambio_usd"]])
                voce["resa_euro"] = {n: variazione(se, n) for n in fin}
            out[lato] = voce
        else:
            out[lato] = None if not etf else {"etf": etf, "mancante": True}
    membri = {t: px[t] for t in (sett.get("membri") or []) if t in px}
    out["ampiezza"] = ampiezza(membri, 50)
    out["dispersione"] = dispersione(membri, 60)
    righe = []
    for t, s in membri.items():
        rif = rif_eu if "." in t else rif_usa
        righe.append({"ticker": t, "resa_20": variazione(s, 20), "resa_60": variazione(s, 60),
                      "fr_60": forza_relativa(s, px[rif], [60])[60] if rif in px else None,
                      "sopra_ma50": bool(s.iloc[-1] > s.tail(50).mean()) if len(s) >= 50 else None})
    righe.sort(key=lambda r: -1e9 if r["fr_60"] is None else -r["fr_60"])
    out["membri"] = righe
    out["membri_mancanti"] = [t for t in (sett.get("membri") or []) if t not in px]
    return out


def _fr60(sett: dict, px: dict[str, pd.Series], imp: dict) -> float | None:
    etf, rif = sett.get("usa"), imp["riferimenti"]["usa"]
    if not etf or etf not in px or rif not in px:
        return None
    return variazione(rapporto(px[etf], px[rif]), 60)


def _classifica(valori: dict[str, float | None]) -> dict[str, int]:
    ordinati = sorted((v, k) for k, v in valori.items() if v is not None)
    return {k: i + 1 for i, (v, k) in enumerate(reversed(ordinati))}


def misura(prezzi: dict, imp: dict, oggi: date | None = None, sedute_rotazione: int = 20) -> dict:
    px = pulisci(prezzi)
    rif = imp["riferimenti"]["usa"]
    if rif not in px:
        raise ValueError(f"Manca il riferimento {rif}")
    al = px[rif].index[-1]
    px = _taglia(px, al)  # una fonte più avanti del riferimento non sposta in avanti il pannello
    settori = [misura_settore(s, px, imp) for s in imp["elenco"]]
    # Rotazione: posto in classifica (forza relativa USA a 60 sedute) oggi e `sedute_rotazione` sedute fa.
    indice = px[rif].index
    prima = indice[-sedute_rotazione - 1] if len(indice) > sedute_rotazione else None
    oggi_cl = _classifica({s["nome"]: _fr60(s, px, imp) for s in imp["elenco"]})
    prima_cl = _classifica({s["nome"]: _fr60(s, _taglia(px, prima), imp) for s in imp["elenco"]}) if prima is not None else {}
    for s in settori:
        s["posto"] = oggi_cl.get(s["nome"])
        s["posto_prima"] = prima_cl.get(s["nome"])
        s["salita"] = (s["posto_prima"] - s["posto"]) if s["posto"] and s["posto_prima"] else None
    settori.sort(key=lambda s: s["posto"] or 99)
    return {"data": (oggi or date.today()).isoformat(), "al": al.date().isoformat(),
            "rotazione_dal": prima.date().isoformat() if prima is not None else None,
            "finestre": [int(n) for n in imp["finestre"]], "riferimenti": imp["riferimenti"], "settori": settori}


# ── testo ────────────────────────────────────────────────────────────

def _fmt(x, f="+.1%"):
    return "n.d." if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, f).replace(".", ",")


def in_markdown(esito: dict, nome: str | None = None) -> str:
    fin = esito["finestre"]
    settori = [s for s in esito["settori"] if nome is None or s["slug"] == slug(nome)]
    titolo = f"# Settori · {settori[0]['nome']}" if nome and settori else "# Settori · forza relativa e rotazione"
    righe = [titolo, "", f"Chiusura del **{esito['al']}** · Elaborazione del {esito['data']}. "
             f"ETF USA contro {esito['riferimenti']['usa']}, ETF europei in euro contro lo STOXX 600.", ""]
    if nome is None:
        righe += ["| # | Settore | Quadrante | FR 20 | FR 60 | FR 120 | Resa 60 in € | Ampiezza | Dispersione | Posti in 20 sedute |",
                  "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for s in settori:
            u = s.get("usa") or {}
            fr = u.get("forza_relativa") or {}
            q = (u.get("rrg") or {}).get("quadrante", "n.d.")
            amp = s["ampiezza"]
            righe.append(f"| {s.get('posto') or '–'} | {s['nome']} ({u.get('etf', 'n.d.')}) | {q} | "
                         + " | ".join(_fmt(fr.get(n)) for n in fin) + " | "
                         + f"{_fmt((u.get('resa_euro') or {}).get(60))} | "
                         + (f"{_fmt(amp['quota'], '.0%')} ({amp['sopra']}/{amp['validi']})" if amp["validi"] else "n.d.")
                         + f" | {_fmt(s['dispersione'], '.1%')} | {('=' if s['salita'] == 0 else _fmt(s['salita'], '+d')) if s['salita'] is not None else 'n.d.'} |")
        righe.append("")
    for s in settori:
        if nome is None:
            break
        for lato, etichetta in (("usa", "USA"), ("europa", "Europa")):
            v = s.get(lato)
            if not v:
                continue
            if v.get("mancante"):
                righe += [f"**{etichetta}** {v['etf']}: dati mancanti.", ""]
                continue
            r = v.get("rrg") or {}
            righe += [f"## {etichetta} · {v['etf']} contro {v['riferimento']}", "",
                      f"Quadrante **{r.get('quadrante', 'n.d.')}** (forza {_fmt(r.get('forza'), '.1f')}, "
                      f"slancio {_fmt(r.get('slancio'), '.1f')}). Dal massimo a un anno {_fmt(v.get('dal_massimo'))}.", "",
                      "| Misura | " + " | ".join(f"{n} sedute" for n in fin) + " |", "|---|" + "---:|" * len(fin),
                      "| Forza relativa | " + " | ".join(_fmt(v["forza_relativa"].get(n)) for n in fin) + " |",
                      "| Resa | " + " | ".join(_fmt(v["resa"].get(n)) for n in fin) + " |"]
            if v.get("resa_euro"):
                righe.append("| Resa in euro | " + " | ".join(_fmt(v["resa_euro"].get(n)) for n in fin) + " |")
            righe.append("")
        amp = s["ampiezza"]
        righe += [f"**Ampiezza** {_fmt(amp['quota'], '.0%')} dei membri sopra la media a 50 ({amp['sopra']}/{amp['validi']}). "
                  f"**Dispersione** a 60 sedute {_fmt(s['dispersione'], '.1%')}.", "",
                  "| Membro | Resa 20 | Resa 60 | FR 60 | Sopra MA50 |", "|---|---:|---:|---:|:---:|"]
        for m in s["membri"]:
            righe.append(f"| {m['ticker']} | {_fmt(m['resa_20'])} | {_fmt(m['resa_60'])} | {_fmt(m['fr_60'])} | "
                         f"{'sì' if m['sopra_ma50'] else ('no' if m['sopra_ma50'] is False else 'n.d.')} |")
        if s["membri_mancanti"]:
            righe += ["", "Senza dati: " + ", ".join(s["membri_mancanti"]) + "."]
        righe.append("")
    righe += ["Forza relativa (FR) = variazione del rapporto ETF/riferimento nelle sedute comuni. Quadranti: forza = "
              "rapporto diviso per la sua media a 50 sedute (100 = in linea), slancio = forza contro 10 sedute prima. "
              "Ampiezza = quota dei membri (S&P 100 e STOXX 50) sopra la media a 50; dispersione = deviazione standard "
              "delle rese a 60 sedute tra i membri. Fonte Yahoo Finance, chiusure rettificate.", ""]
    return "\n".join(righe)


def _json(o):
    if isinstance(o, dict):
        return {str(k): _json(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_json(v) for v in o]
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def esegui(config: Config, settore: str | None = None, oggi: date | None = None, prezzi: dict | None = None,
           scrivi: bool = True) -> str:
    oggi = oggi or date.today()
    imp = impostazioni(config)
    if settore and slug(settore) not in {slug(s["nome"]) for s in imp["elenco"]}:
        raise ValueError(f"Settore sconosciuto: {settore}. Validi: " + ", ".join(s["nome"] for s in imp["elenco"]))
    if prezzi is None:
        from .hub_storia import prezzi as chiusure
        prezzi = chiusure(config, simboli(imp), oggi, 500)
    esito = misura(prezzi, imp, oggi)
    testo = in_markdown(esito, settore)
    if scrivi:
        cartella = config.cartella_dati / "settori"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.json").write_text(json.dumps(_json(esito), ensure_ascii=False), encoding="utf-8")
        (cartella / "panoramica.md").write_text(in_markdown(esito), encoding="utf-8")
        for s in esito["settori"]:
            if settore is None or s["slug"] == slug(settore):
                (cartella / f"settore-{s['slug']}.md").write_text(in_markdown(esito, s["nome"]), encoding="utf-8")
    return testo


# ── mappa del mercato (B-089) ─────────────────────────────────────────

def mappa(chiusure: dict, controvalori: dict, imp: dict, sedute_cv: int = 20) -> dict:
    """Riquadri per settore: peso = quota del controvalore medio scambiato (prezzo × volume) a `sedute_cv` sedute.

    Rese a 1 seduta, 5 sedute e 21 sedute nella valuta del titolo. Un titolo senza volumi pesa come la mediana del
    settore, così resta visibile. I pesi di ogni settore sommano a 1; `peso_mercato` dà la quota sul totale.
    """
    px = pulisci(chiusure)
    cv = pulisci(controvalori)
    settori, totale = [], 0.0
    for sett in imp["elenco"]:
        righe = []
        for t in sett.get("membri") or []:
            s = px.get(t)
            if s is None or len(s) < 2:
                continue
            v = cv.get(t)
            media = float(v.tail(sedute_cv).mean()) if v is not None and len(v) else None
            righe.append({"ticker": t, "cv": media if media and media > 0 else None, "prezzo": float(s.iloc[-1]),
                          "al": s.index[-1].date().isoformat(), "resa_1g": variazione(s, 1), "resa_5g": variazione(s, 5),
                          "resa_1m": variazione(s, 21)})
        if not righe:
            continue
        noti = sorted(r["cv"] for r in righe if r["cv"])
        mediana = noti[len(noti) // 2] if noti else 1.0
        for r in righe:
            r["stimato"] = r["cv"] is None
            r["cv"] = r["cv"] or mediana
        somma = sum(r["cv"] for r in righe)
        for r in righe:
            r["peso"] = r["cv"] / somma
        righe.sort(key=lambda r: -r["peso"])
        media_pesata = {k: sum(r["peso"] * r[k] for r in righe if r[k] is not None) for k in ("resa_1g", "resa_5g", "resa_1m")}
        settori.append({"nome": sett["nome"], "slug": slug(sett["nome"]), "cv": somma, "titoli": righe, **media_pesata})
        totale += somma
    for s in settori:
        s["peso_mercato"] = s["cv"] / totale if totale else None
    settori.sort(key=lambda s: -s["cv"])
    return {"settori": settori, "sedute_controvalore": sedute_cv}
