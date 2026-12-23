"""Sensore del rischio geopolitico: indice GPR di Caldara e Iacoviello (23/12/2026).

Nato dalla lezione del petrolio short (idee/trade/2026-12-13-petrolio-corto-distensione-iran.md): la premessa
geopolitica non era più leggibile. L'indice conta gli articoli di 10 quotidiani su minacce e atti geopolitici, ogni
giorno dal 1985 (Caldara e Iacoviello, «Measuring Geopolitical Risk», AER 2022). È gratuito, sul sito degli autori:
https://www.matteoiacoviello.com/gpr.htm. **Esce una volta alla settimana, il lunedì**, quindi la data dell'ultimo
dato va sempre scritta accanto al numero: a metà settimana il dato ha già 3-4 giorni.

- Livello: media a 7 giorni contro media a 30 giorni (rapporto) e percentile della media a 7 giorni sull'ultimo anno.
- Stato: «sale» se il rapporto supera `soglia_sale`, «scende» se va sotto `soglia_scende`, altrimenti «stabile».
  Minacce e atti sono separati: gli atti (attacchi veri) contano più delle minacce per il petrolio.
- È un indice di attenzione, non una probabilità: dice se la tensione sale o scende, non di quanto si muoverà un prezzo.

Gira nel mattino pubblico (il container di Claude non raggiunge il sito). Il legame con le idee aperte, che sono
private, lo fa `collega` nel repo privato (`mattino_pubblico.rifinisci`). La rete sta solo in `scarica`.
"""
from __future__ import annotations

import io
import json
import re
from datetime import date, datetime, timezone
from typing import Callable

import pandas as pd

PAGINA = "https://www.matteoiacoviello.com/gpr.htm"
FILE_RISERVA = "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"
PREDEFINITI = {"soglia_sale": 1.2, "soglia_scende": 0.8, "giorni_vecchio": 10}
COLONNE = {"totale": "GPRD", "atti": "GPRD_ACT", "minacce": "GPRD_THREAT"}


def link_giornaliero(html: str, base: str = PAGINA) -> str | None:
    """Il link al file giornaliero «recent» in formato Excel, letto dalla pagina (il nome cambia con la data)."""
    for href in re.findall(r'href=["\']([^"\']+\.xlsx?)["\']', html, flags=re.I):
        if "daily" in href.lower() and "recent" in href.lower():
            return href if href.startswith("http") else base.rsplit("/", 1)[0] + "/" + href.lstrip("./")
    return None


def leggi_tabella(df: pd.DataFrame) -> pd.DataFrame:
    """Colonne totale/atti/minacce indicizzate per giorno. Il giorno sta in `date` o in `DAY` (AAAAMMGG)."""
    nomi = {str(c).strip().upper(): c for c in df.columns}
    if "DATE" in nomi:
        giorni = pd.to_datetime(df[nomi["DATE"]], errors="coerce")
    elif "DAY" in nomi:
        giorni = pd.to_datetime(df[nomi["DAY"]].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    else:
        raise ValueError("colonna del giorno non trovata (date o DAY)")
    out = pd.DataFrame({k: pd.to_numeric(df[nomi[v]], errors="coerce") for k, v in COLONNE.items() if v in nomi})
    if "totale" not in out:
        raise ValueError("colonna GPRD non trovata")
    out.index = giorni
    return out[out.index.notna()].sort_index().dropna(subset=["totale"])


def calcola(t: pd.DataFrame, oggi: date, p: dict | None = None) -> dict:
    p = {**PREDEFINITI, **(p or {})}
    ultimo = t.index[-1].date()
    voci = {}
    for k in t.columns:
        s = t[k].dropna()
        if len(s) < 30:
            continue
        m7, m30 = s.rolling(7).mean(), s.rolling(30).mean()
        anno = m7[m7.index > m7.index[-1] - pd.Timedelta(days=365)].dropna()
        rapporto = float(m7.iloc[-1] / m30.iloc[-1]) if m30.iloc[-1] else None
        voci[k] = {"ultimo": round(float(s.iloc[-1]), 1), "media_7": round(float(m7.iloc[-1]), 1),
                   "media_30": round(float(m30.iloc[-1]), 1),
                   "rapporto_7_30": round(rapporto, 2) if rapporto is not None else None,
                   "percentile_1a": round(float((anno <= m7.iloc[-1]).mean() * 100)) if len(anno) else None}
    r = (voci.get("totale") or {}).get("rapporto_7_30")
    stato = None if r is None else "sale" if r >= p["soglia_sale"] else "scende" if r <= p["soglia_scende"] else "stabile"
    eta = (oggi - ultimo).days
    return {"data": oggi.isoformat(), "dato_del": ultimo.isoformat(), "giorni_dal_dato": eta,
            "vecchio": eta > p["giorni_vecchio"], "stato": stato, "voci": voci,
            "storia_30": [[g.date().isoformat(), round(float(v), 1)] for g, v in t["totale"].tail(30).items()],
            "fonte": PAGINA, "nota": "esce il lunedì; indice di attenzione dei giornali, non una probabilità"}


def scarica(http: Callable[[str], bytes] | None = None) -> pd.DataFrame:  # pragma: no cover - rete
    import urllib.request

    def _get(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (desk-calcolo)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    http = http or _get
    try:
        url = link_giornaliero(http(PAGINA).decode("utf-8", "replace")) or FILE_RISERVA
    except Exception:
        url = FILE_RISERVA
    return leggi_tabella(pd.read_excel(io.BytesIO(http(url))))


def raccogli(config, oggi: date | None = None, scarica: Callable[[], pd.DataFrame] = scarica) -> dict:
    oggi = oggi or date.today()
    p = {k: v for k, v in ((getattr(config, "dati", None) or {}).get("geopolitica") or {}).items() if k != "idee"}
    try:
        esito = calcola(scarica(), oggi, p)
        esito["errore"] = None
    except Exception as e:  # la fonte è settimanale: un errore non deve fermare il mattino
        esito = {"data": oggi.isoformat(), "dato_del": None, "stato": None, "voci": {}, "errore": str(e)[:300],
                 "fonte": PAGINA}
    esito["creato"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    d = config.cartella_dati / "geopolitica"
    d.mkdir(parents=True, exist_ok=True)
    (d / "ultimo.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def _data(g: str | None) -> str:
    return datetime.strptime(g, "%Y-%m-%d").strftime("%d/%m/%Y") if g else "—"


def riga_brief(e: dict) -> str | None:
    """Una riga solo se la tensione sale o scende; sempre con la data del dato."""
    if e.get("errore") or e.get("stato") not in ("sale", "scende"):
        return None
    v = e["voci"]["totale"]
    atti = (e["voci"].get("atti") or {}).get("rapporto_7_30")
    pezzo = f", atti {atti:.2f}×" if atti is not None else ""
    toccate = [l["idea"] for l in e.get("legami") or [] if l.get("effetto") == "contro"]
    coda = f" Contro le idee: {', '.join(toccate)}." if toccate else ""
    return (f"Rischio geopolitico (indice GPR, dato del {_data(e['dato_del'])}, esce il lunedì): {e['stato']}, media a "
            f"7 giorni {v['rapporto_7_30']:.2f}× quella a 30{pezzo}, {v['percentile_1a']}° percentile dell'anno.{coda}")


def collega(esito: dict, idee: dict, attive: set[str]) -> dict:
    """Legame con le premesse geopolitiche delle idee aperte (privato). `idee`: {id: {"se_sale": "contro"|"a favore",
    "premessa": testo}} da config/desk.yaml `geopolitica.idee`; entrano solo le idee attive nel paper."""
    out = []
    for i, v in (idee or {}).items():
        if i not in attive:
            continue
        se_sale = v.get("se_sale", "contro")
        st = esito.get("stato")
        effetto = (se_sale if st == "sale" else ("a favore" if se_sale == "contro" else "contro") if st == "scende"
                   else "neutro")
        out.append({"idea": i, "premessa": v.get("premessa", ""), "se_sale": se_sale,
                    "effetto": effetto if st else "dato mancante"})
    esito["legami"] = out
    esito["riga_brief"] = riga_brief(esito)
    return esito


def in_markdown(e: dict) -> str:
    righe = ["# Rischio geopolitico (indice GPR di Caldara e Iacoviello)", ""]
    if e.get("errore"):
        return "\n".join(righe + [f"Dato non disponibile oggi: {e['errore']}", "", f"Fonte: {e.get('fonte')}", ""])
    righe += [f"**Dato del {_data(e['dato_del'])}** ({e['giorni_dal_dato']} giorni fa; il file esce il lunedì)"
              + (" — **dato vecchio**" if e.get("vecchio") else "") + f". Stato: **{e.get('stato') or '—'}**.", "",
              "| Serie | Ultimo giorno | Media 7 g | Media 30 g | 7 g / 30 g | Percentile dell'anno |",
              "|---|---:|---:|---:|---:|---:|"]
    nomi = {"totale": "Indice", "atti": "Atti (attacchi)", "minacce": "Minacce"}
    for k, v in e.get("voci", {}).items():
        righe.append(f"| {nomi.get(k, k)} | {v['ultimo']} | {v['media_7']} | {v['media_30']} | "
                     f"{v['rapporto_7_30']} | {v['percentile_1a']}° |")
    if e.get("legami"):
        righe += ["", "## Premesse geopolitiche delle idee aperte", "", "| Idea | Premessa | Se la tensione sale | Oggi |",
                  "|---|---|---|---|"]
        righe += [f"| `{l['idea']}` | {l['premessa']} | {l['se_sale']} | {l['effetto']} |" for l in e["legami"]]
    righe += ["", f"È un indice di attenzione dei giornali, non una probabilità. Fonte: {e.get('fonte')}", ""]
    return "\n".join(righe)
