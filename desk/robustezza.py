"""Controllo di robustezza delle strategie promosse e registro delle varianti provate dal desk.

Per una strategia (un titolo o un universo; i portafogli di strategie no, le loro componenti sì):
- **parametri vicini**: ogni parametro numerico della scelta finale della walk-forward a ±25% (interi) o ±10% (decimali); Sharpe su tutta la
  storia di ogni vicino. Tiene se nessun vicino scende sotto metà dello Sharpe della scelta (né sotto zero);
- **sottoperiodi**: la storia divisa in tre parti uguali, Sharpe della strategia e del confronto in ciascuna;
- **costi doppi**: walk-forward rifatta con i costi raddoppiati, Sharpe fuori campione;
- **Sharpe deflazionato sul desk**: come quello del verdetto, ma con i tentativi di tutto il desk (registro);
- **costo di pareggio** (B-031 e B-033): il costo per unità scambiata che azzera il rendimento
  composto fuori campione, con i parametri scelti dalla walk-forward tenuti fissi. Informativo, non cambia l'esito.
  Per i portafogli usa lordi e rotazione per barra della stessa simulazione, incluse le uscite e i cambi di blocco.

Esito: «solida» se i vicini tengono, almeno 2 sottoperiodi su 3 hanno Sharpe positivo e con i costi doppi lo Sharpe
fuori campione resta almeno 0,4; altrimenti «fragile» con i motivi. Il registro `dati/backtest/registro_varianti.json`
conta le combinazioni di ogni file più i vicini provati qui, con la storia del totale.
"""

from __future__ import annotations

import dataclasses
import json
import math
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as bt
from . import liquidita
from . import portafogli as pf
from .combinata import StrategiaCombinata

VARIAZIONE = 0.25  # finestre e conteggi (interi)
VARIAZIONE_DECIMALI = 0.10  # soglie (decimali): ±25% su un rapporto vicino a 1 come VIX/VIX3M uscirebbe dal dominio
SOGLIA_COSTI_DOPPI = 0.4
REGISTRO = "registro_varianti.json"


def vicini(p: dict) -> list[dict]:
    fuori = []
    for k, v in p.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v == 0:
            continue
        d = VARIAZIONE if isinstance(v, int) else VARIAZIONE_DECIMALI
        for f in (1 - d, 1 + d):
            nuovo = max(1, round(v * f)) if isinstance(v, int) else round(v * f, 6)
            if nuovo != v:
                fuori.append({**p, k: nuovo})
    return fuori


def _rendimenti(c, s, p) -> pd.Series:
    if isinstance(s, pf.StrategiaMulti):
        return pf.rendimenti_multi(c, s, p)[0]
    return bt.rendimenti(c, s, p)[0]


def _confronto(c, s) -> pd.Series:
    if isinstance(s, pf.StrategiaMulti):
        cm = pf._marca(c, s)
        return c[pf._negoziabili(cm)].pct_change().mean(axis=1)
    return c.pct_change()


def _fuori_campione(c, s) -> pd.Series:
    if isinstance(s, pf.StrategiaMulti):
        return pf.walk_forward_multi(c, s)[0]
    return bt.walk_forward(c, s)[0]


def lordi_e_rotazione(c: pd.Series, s: bt.Strategia, scelte: list[dict]) -> tuple[pd.Series, pd.Series]:
    """Fuori campione con i parametri scelti fissi: rendimento lordo e unità scambiate per barra.

    Ricalcola i blocchi come `bt.walk_forward` a costo zero e a 1 pb: la differenza è la rotazione, esatta per il
    motore (stesse uscite, stessa esecuzione, stessi raccordi fra blocchi)."""
    zero = dataclasses.replace(s, costi_bps=0.0)
    uno = dataclasses.replace(s, costi_bps=1.0)
    tagli = np.linspace(0, len(c), len(scelte) + 2, dtype=int)
    lordi, rot = [], []
    for sc in scelte:
        k = sc["blocco"]
        fino = c.iloc[:tagli[k + 1]]
        inizio = c.index[tagli[k]]
        r0 = bt.rendimenti(fino, zero, sc["parametri"])[0]
        r1 = bt.rendimenti(fino, uno, sc["parametri"])[0]
        lordi.append(r0[r0.index >= inizio])
        rot.append(((r0 - r1) * 10_000).clip(lower=0)[r0.index >= inizio])
    return pd.concat(lordi), pd.concat(rot)


def costo_di_pareggio(lordi: pd.Series, rotazione: pd.Series) -> dict:
    """Costo in pb per unità scambiata che porta a zero il rendimento composto. Bisezione: è monotono nel costo."""
    g = np.asarray(lordi, dtype=float)
    k = np.asarray(rotazione, dtype=float)
    if len(g) == 0:
        return {"caso": "senza_dati", "bps": None}
    if not (k.sum() > 0):
        return {"caso": "senza_rotazione", "bps": None}

    def logcomposto(bps: float) -> float:
        netti = g - k * (bps / 10_000)
        return -math.inf if (netti <= -1).any() else float(np.log1p(netti).sum())

    if not (logcomposto(0.0) > 0):
        return {"caso": "in_perdita_senza_costi", "bps": None}
    # Al limite superiore il costo azzera tutto il patrimonio in almeno una barra.
    # Un tetto fisso può troncare la radice per portafogli con pochissima rotazione.
    scambi = k > 0
    basso, alto = 0.0, float(np.min((1 + g[scambi]) / k[scambi])) * 10_000
    for _ in range(100):
        medio = (basso + alto) / 2
        basso, alto = (medio, alto) if logcomposto(medio) > 0 else (basso, medio)
    return {"caso": "pareggio", "bps": (basso + alto) / 2}


def riga_pareggio(p: dict, costi_bps: float, tasso: str = "zero") -> str:
    costi = f"{costi_bps:g}".replace(".", ",")
    if p["caso"] == "pareggio":
        margine = f"{p['bps'] / costi_bps:.1f}".replace(".", ",") + " volte" if costi_bps else "costi attuali zero"
        return (f"- Costo di pareggio: il rendimento composto fuori campione si azzera a {bt._f(p['bps'])} pb per "
                f"unità scambiata (la scheda ne usa {costi} pb, margine {margine}); parametri scelti fissi, tasso "
                f"{tasso}, costi nella valuta del titolo (il cambio EUR non è incluso).")
    testi = {"in_perdita_senza_costi": "fuori campione la strategia è già in perdita senza costi",
             "senza_rotazione": "nessuno scambio fuori campione",
             "senza_dati": "nessuna barra fuori campione"}
    return f"- Costo di pareggio: {testi.get(p['caso'], p['caso'])}."


def esamina(c, s, base: dict, tentativi_desk: int) -> dict:
    if isinstance(s, bt.Strategia):
        c = c.dropna().astype(float)
        if s.dal:
            c = c[c.index >= pd.Timestamp(s.dal)]
    tasso = liquidita.tassi(s, c.index)
    r_base = _rendimenti(c, s, base)
    conf = bt.per_sharpe(_confronto(c, s).reindex(r_base.index).fillna(0), tasso)
    r_base = bt.per_sharpe(r_base, tasso)
    sh_base = bt.sharpe(r_base)
    prove_vicini = []
    for p in vicini(base):
        try:
            r = bt.per_sharpe(_rendimenti(c, s, p), tasso)
            prove_vicini.append({"parametri": p, "sharpe": bt.sharpe(r)})
        except Exception as e:  # un vicino fuori dominio (es. finestra troppo lunga) non ferma il controllo
            prove_vicini.append({"parametri": p, "sharpe": float("nan"), "errore": type(e).__name__})
    sh_v = [x["sharpe"] for x in prove_vicini if math.isfinite(x["sharpe"])]
    vicini_ok = all(x >= max(0.0, sh_base / 2) for x in sh_v) if sh_v else True
    tagli = np.linspace(0, len(r_base), 4, dtype=int)
    periodi = []
    for a, b in zip(tagli[:-1], tagli[1:]):
        pezzo = r_base.iloc[a:b]
        periodi.append({"dal": str(pezzo.index[0].date()), "al": str(pezzo.index[-1].date()),
                        "sharpe": bt.sharpe(pezzo), "confronto": bt.sharpe(conf.iloc[a:b])})
    positivi = sum(1 for x in periodi if x["sharpe"] > 0)
    if isinstance(s, bt.Strategia):
        oos, _, scelte = bt.walk_forward(c, s)
        pareggio = costo_di_pareggio(*lordi_e_rotazione(c, s, scelte))
    else:
        sim, _ = pf.walk_forward_multi_dettaglio(c, s)
        oos = sim.netti
        pareggio = costo_di_pareggio(sim.lordi, sim.rotazione)
    doppi = dataclasses.replace(s, costi_bps=float(s.costi_bps) * 2)
    if getattr(s, "aperture", None) is not None:
        doppi.aperture = s.aperture
    oos = bt.per_sharpe(oos, tasso)
    oos_doppi = bt.per_sharpe(_fuori_campione(c, doppi), tasso)
    sh_doppi = bt.sharpe(oos_doppi)
    dsr_desk = bt.sharpe_deflazionato(oos, tentativi_desk, [sh_base] + sh_v)
    motivi = []
    if not vicini_ok:
        motivi.append(f"un parametro vicino scende a Sharpe {bt._f(min(sh_v))} (scelta {bt._f(sh_base)})")
    if positivi < 2:
        motivi.append(f"solo {positivi} sottoperiodi su 3 con Sharpe positivo")
    if not (sh_doppi >= SOGLIA_COSTI_DOPPI):
        motivi.append(f"con i costi doppi lo Sharpe fuori campione è {bt._f(sh_doppi)}")
    return {"parametri": base, "sharpe_scelta": sh_base, "vicini": prove_vicini, "vicini_tengono": vicini_ok,
            "sottoperiodi": periodi, "sharpe_fuori_campione": bt.sharpe(oos), "sharpe_costi_doppi": sh_doppi,
            "tentativi_desk": tentativi_desk, "sharpe_deflazionato_desk": dsr_desk, "costi_bps": float(s.costi_bps),
            "costo_di_pareggio": pareggio, "tasso_privo_di_rischio": s.liquidita or "zero",
            "esito": "solida" if not motivi else "fragile", "motivi": motivi}


def sezione(e: dict, oggi: date) -> str:
    v = [x["sharpe"] for x in e["vicini"] if math.isfinite(x["sharpe"])]
    righe = [f"## Robustezza ({oggi.isoformat()}, `desk robustezza`)", "",
             f"**Esito: {e['esito'].upper()}**" + (" · " + "; ".join(e["motivi"]) if e["motivi"] else
                                                   " · parametri vicini, sottoperiodi e costi doppi reggono."), "",
             f"- Parametri della scelta finale: `{json.dumps(e['parametri'], ensure_ascii=False)}`, Sharpe su tutta "
             f"la storia {bt._f(e['sharpe_scelta'])}.",
             f"- Parametri vicini (±25% gli interi, ±10% i decimali, {len(e['vicini'])} prove): Sharpe da {bt._f(min(v)) if v else 'n.d.'} "
             f"a {bt._f(max(v)) if v else 'n.d.'}.",
             "- Sottoperiodi (strategia / confronto): " + "; ".join(
                 f"{x['dal'][:4]}-{x['al'][:4]} {bt._f(x['sharpe'])} / {bt._f(x['confronto'])}"
                 for x in e["sottoperiodi"]) + ".",
             f"- Costi doppi: Sharpe fuori campione {bt._f(e['sharpe_costi_doppi'])} "
             f"(con i costi normali {bt._f(e['sharpe_fuori_campione'])}).",
             *([riga_pareggio(e["costo_di_pareggio"], e.get("costi_bps", 0), e.get("tasso_privo_di_rischio", "zero"))]
               if "costo_di_pareggio" in e else []),
             f"- Sharpe deflazionato contando i {e['tentativi_desk']} tentativi di tutto il desk: "
             f"{bt._f(e['sharpe_deflazionato_desk'])} (informativo: il verdetto usa i tentativi del file).", ""]
    return "\n".join(righe)


def scrivi_nel_file(percorso: Path, e: dict, oggi: date) -> None:
    testo = percorso.read_text(encoding="utf-8")
    testo = re.sub(r"\n## Robustezza \(.*?(?=\n## |\Z)", "\n", testo, flags=re.S).rstrip() + "\n\n"
    percorso.write_text(testo + sezione(e, oggi), encoding="utf-8")


def promosse(cartella: Path) -> list[Path]:
    fuori = []
    for f in sorted(cartella.glob("*.md")):
        t = f.read_text(encoding="utf-8")
        stato = re.search(r"Stato:\s*(.*)$", t, re.M)
        if stato and "paper trading" in stato.group(1) and "**Verdetto: PROMOSSA**" in t and "componenti:" not in t:
            fuori.append(f)
    return fuori


def aggiorna_registro(cartella_dati: Path, cartella_strategie: Path, oggi: date, vicini_provati: dict | None = None
                      ) -> dict:
    percorso = cartella_dati / "backtest" / REGISTRO
    reg = json.loads(percorso.read_text(encoding="utf-8")) if percorso.is_file() else {"file": {}, "storia": []}
    for f in sorted(cartella_strategie.glob("*.md")):
        try:
            s = bt.leggi_strategia(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(s, StrategiaCombinata):
            continue
        voce = reg["file"].setdefault(f.stem, {"vicini": 0})
        voce["combinazioni"] = len(s.combinazioni())
    for nome, n in (vicini_provati or {}).items():
        reg["file"].setdefault(nome, {"combinazioni": 0})["vicini"] = n
    totale = sum(v.get("combinazioni", 0) + v.get("vicini", 0) for v in reg["file"].values())
    reg["totale"] = totale
    if not reg["storia"] or reg["storia"][-1]["data"] != oggi.isoformat():
        reg["storia"].append({"data": oggi.isoformat(), "totale": totale})
    else:
        reg["storia"][-1]["totale"] = totale
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(reg, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return reg
