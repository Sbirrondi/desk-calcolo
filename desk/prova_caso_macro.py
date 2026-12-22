"""Prova del caso per le idee macro a regole (FX e materie), come la regola (g) delle tesi (22/12/2026).

Per ogni idea:
- **p del caso**: probabilità di chiudere in guadagno (obiettivo prima dello stop, o in utile alla scadenza) per un
  cammino senza deriva alla volatilità dell'idea (`prob_barriere.p_successo`);
- **p netta**: la stessa con i costi: commissioni andata e ritorno e carry dello strumento (col broker se c'è il
  blocco del conto UE, altrimenti quello dei benchmark per i cambi; per i future sulle materie il roll non è misurato).
  Stop e obiettivo restano sul prezzo di mercato; alla scadenza l'idea chiude in guadagno solo se il prezzo ha fatto
  più di commissioni e carry contro di tutto l'orizzonte (`prob_barriere.probabilita(soglia=...)`). Il carry pagato
  o incassato prima di toccare l'obiettivo non è contato: con obiettivi a 2 volte lo stop non cambia l'esito;
- **punti dalla storia**: una regola guadagna punti solo con la sua pagella (`dati/pagella/idee_macro.json`): almeno
  `chiuse_minime` idee chiuse della sua famiglia, e i punti sono i successi oltre quelli attesi dal caso, in centesimi;
- **p nostra** = p netta + punti; **vantaggio** = p nostra − p del caso.

Sotto `vantaggio_minimo` (0,03, come per le tesi) l'idea è «in osservazione»: resta nei file e nella pagella, ma il
brief la presenta così e non è un'idea da eseguire. Funzioni pure, nessuna rete.
"""
from __future__ import annotations

from .prob_barriere import probabilita

PREDEFINITI = {
    "vantaggio_minimo": 0.03,
    "chiuse_minime": 20,
    # Commissioni andata e ritorno in % del nozionale, stime prudenti dalle tariffe pubbliche IBKR a commissione
    # fissa (dicembre 2026): FX spot 0,2 pb per lato con minimo, micro future 1-2 $ per lato su 3-15 k€, ETC 0,05% con
    # minimo. Da rivedere con i primi eseguiti veri.
    "costi_pct": {"spot": 0.01, "future": 0.03, "etc": 0.15, "etf": 0.15},
}


def punti_storia(pagella: dict | None, famiglia: str, chiuse_minime: int) -> tuple[int, str]:
    f = ((pagella or {}).get("famiglie") or {}).get(famiglia) or {}
    chiuse = f.get("chiuse") or 0
    if chiuse < chiuse_minime:
        return 0, f"storia della regola: {chiuse} idee chiuse su {chiuse_minime} necessarie, nessun punto"
    punti = round(100 * ((f.get("successi") or 0) - (f.get("successi_attesi_caso") or 0)) / chiuse)
    return punti, f"storia della regola: {f.get('successi')} successi su {chiuse} contro {f.get('successi_attesi_caso')} attesi"


def prova(idea: dict, famiglia: str, tipo_strumento: str, carry_pp: float | None, p: dict | None = None,
          pagella: dict | None = None) -> dict | None:
    """Esito della prova per un'idea con ingresso, stop, obiettivo, `vol_pct` e `sedute`. None senza i dati."""
    p = {**PREDEFINITI, **(p or {})}
    x, stop, ob, vol, sedute = (idea.get(k) for k in ("ingresso", "stop", "obiettivo", "vol_pct", "sedute"))
    if not all(v is not None for v in (x, stop, ob, vol, sedute)):
        return None
    caso = probabilita(x, stop, ob, vol, sedute)
    if not caso:
        return None
    commissioni = p["costi_pct"].get(tipo_strumento, p["costi_pct"]["future"])
    costo = commissioni - (carry_pp or 0) * sedute / 252   # in % del nozionale; carry a favore = costo negativo
    netta = probabilita(x, stop, ob, vol, sedute, soglia=costo / 100) or {"p_successo": 0.0}
    punti, perche = punti_storia(pagella, famiglia, p["chiuse_minime"])
    p_nostra = round(netta["p_successo"] + punti / 100, 3)
    vantaggio = round(p_nostra - caso["p_successo"], 3)
    return {"p_caso": caso["p_successo"], "p_netta": netta["p_successo"], "punti": punti, "punti_perche": perche,
            "p_nostra": p_nostra, "vantaggio": vantaggio, "costo_pct": round(costo, 3),
            "commissioni_pct": commissioni, "carry_pp": carry_pp, "strumento": tipo_strumento,
            "passa": vantaggio >= p["vantaggio_minimo"] - 1e-9}


def applica(idee: list[dict], famiglia: str, tipo_predefinito: str, carry_di, p: dict | None = None,
            pagella: dict | None = None) -> list[dict]:
    """Mette `prova_caso` e `stato` in ogni idea. `carry_di(idea)` dà il carry annuo in pp a favore dell'idea; se
    l'idea ha il blocco del conto UE valgono il suo strumento e il carry col broker."""
    for i in idee:
        ue = i.get("ue") or {}
        tipo = ue.get("tipo") if ue.get("realizzabile") else tipo_predefinito
        carry = ue.get("carry_broker_pp") if ue.get("carry_broker_pp") is not None else carry_di(i)
        esito = prova(i, famiglia, tipo or tipo_predefinito, carry, p, pagella)
        if esito:
            i["prova_caso"] = esito
            i["stato"] = "proposta" if esito["passa"] else "in osservazione"
    return idee


def breve(i: dict) -> str:
    """Pezzo per la riga del brief: vuoto se l'idea passa la prova."""
    t = i.get("prova_caso")
    if not t or t["passa"]:
        return ""
    return (f", in osservazione: chiusa in guadagno {round(100 * t['p_nostra'])}% con i costi contro "
            f"{round(100 * t['p_caso'])}% del caso")


def riga(i: dict) -> str:
    """Frase per la scheda markdown."""
    t = i.get("prova_caso")
    if not t:
        return ""
    def n(x, cif=2):
        return f"{x:+.{cif}f}".replace(".", ",").replace("-0,00", "0,00").replace("+0,00", "0,00")
    costi = f"commissioni {t['commissioni_pct']:g}%".replace(".", ",") + (
        "" if t["carry_pp"] is None else f", carry {n(t['carry_pp'])} pp annui")
    return (f" Prova del caso: chiusa in guadagno {round(100 * t['p_caso'])}% per caso, {round(100 * t['p_netta'])}% "
            f"con i costi ({costi}); {t['punti_perche']}; vantaggio {n(t['vantaggio'])}"
            + (": passa." if t["passa"] else ": **in osservazione** (serve almeno +0,03)."))
