"""B-051. Due rotazioni settoriali in euro, separate dalla graduatoria generale."""

from datetime import date
from pathlib import Path

import pandas as pd

from . import banco_dati as dati, banco_prova, banco_segnali, portafogli
from .banco_classifica import LIMITE_CADUTA, MIN_TRADE, SOGLIA_DSR
from .banco_stat import deflazionato
from .banco_strategie import COSTI_PB, Caso
from .lente_salute import in_euro

COPPIE = (("XBI", "IBB"), ("EXV4.DE", "XPH"))
CAMBIO = "EURUSD=X"


def prepara(dest: Path, cache: Path, oggi: date, offline: bool) -> list[dict]:
    """Riusa il cambio del lotto e include gli ETF nell'impronta degli input."""
    chiusure = dati.leggi(dest, "giorno")[0]
    prezzi = {}
    for ticker in [CAMBIO, *(t for coppia in COPPIE for t in coppia)]:
        if ticker in chiusure:
            prezzi[ticker] = chiusure[ticker]
        elif not offline and ticker != CAMBIO:
            try:
                prezzi[ticker] = dati._yahoo(ticker, "giorno", oggi, cache)["Close"]
            except ValueError:
                continue  # la coppia rimane nel report con il simbolo mancante
    dati.scrivi_csv(dest / "salute.csv.gz", pd.DataFrame(prezzi))
    return calcola(prezzi, banco_segnali.leggi(dest).get("fred:DTB3"))


def _correggi(risultati: list[dict]) -> None:
    """Stessa famiglia di quattro candidati, con o senza remunerazione della cassa."""
    prove = [s for x in risultati for s in x["prove_sharpe"] if s is not None]
    for x in risultati:
        x["dsr"] = deflazionato(x["stat"], prove, banco_prova.FINESTRE["giorno"][0])
        x["prove_dsr"] = len(prove)


def _verdetto(x: dict) -> tuple[str, list[str]]:
    t = x["tbill"]
    r = t or x
    scarti, limiti = [], []
    if r["annuo"] <= r["annuo_pari_esposizione"]:
        scarti.append("non batte il passivo")
    if t is None:
        limiti.append("DTB3 n.d.")
    elif t["annuo"] <= t["annuo_tasso"]:
        scarti.append("non batte i T-bill")
    if r["annuo_costi_doppi"] <= 0:
        scarti.append("nessun margine a costi doppi")
    if sum(f["rendimento_oos"] > 0 for f in r["finestre"]) <= len(r["finestre"]) / 2:
        scarti.append("al più metà delle finestre positive")
    mc = r["monte_carlo"]
    if mc["trade"] < MIN_TRADE or mc["drawdown_p05"] is None:
        limiti.append("pochi trade")
    elif mc["drawdown_p05"] < LIMITE_CADUTA:
        scarti.append(f"caduta simulata peggiore di {LIMITE_CADUTA:.0%}")
    if r["dsr"] is None or r["dsr"] < SOGLIA_DSR:
        limiti.append(f"DSR sotto il {SOGLIA_DSR:.0%} o assente")
    if scarti:
        return "da scartare", scarti + limiti
    if limiti:
        return "inconclusiva", limiti
    return "da verificare", ["una sola coppia, serve una replica"]


def calcola(prezzi: dict[str, pd.Series], dtb3: pd.Series | None) -> list[dict]:
    euro = in_euro(prezzi)
    righe = []
    for coppia in COPPIE:
        nome = "/".join(coppia)
        x = {"coppia": nome}
        righe.append(x)
        try:
            if CAMBIO not in prezzi:
                raise ValueError(f"manca {CAMBIO}")
            for t in coppia:
                if t not in euro:
                    raise ValueError(f"manca {t} convertibile in euro")
            c = pd.DataFrame({t: euro[t] for t in coppia}).dropna().tail(2800)
            s = portafogli.StrategiaMulti(list(c), "momento_relativo")
            # Usiamo solo chiusure note ieri, inclusa quella USA più tardiva.
            varianti = [dict(finestra=f, salto=1, primi=1, ribilancio=21) for f in (60, 120)]
            caso = Caso(s.regola, nome, "giorno", portafogli._marca(c, s), varianti, s)
            if dtb3 is None:
                x.update(banco_prova.prova(caso))
                x["tbill"] = None
            else:
                cambio = prezzi[CAMBIO].reindex(c.index)
                x.update(banco_prova.prova(caso, dtb3=dtb3, cambio=cambio))
        except ValueError as exc:
            x.update(esito="inconclusiva", motivi=[str(exc)])
    valide = [x for x in righe if "stat" in x]
    _correggi(valide)
    _correggi([x["tbill"] for x in valide if x["tbill"]])
    for x in valide:
        x["esito"], x["motivi"] = _verdetto(x)
    return righe


def markdown(righe: list[dict]) -> str:
    def pct(x):
        return "n.d." if x is None else f"{x:.2%}".replace(".", ",")

    testo = ["", "## Rotazioni nella salute in euro", "",
             "Ogni 21 sedute comuni si sceglie l'ETF più forte tra due, con dati fino alla vigilia. "
             "Finestre di 60 e 120 barre, selezione annuale sui tre anni precedenti. "
             "Passivo 50/50 a pari esposizione. Rendimenti annualizzati fuori campione. "
             f"Costi di {COSTI_PB} pb per lato. T-bill in dollari senza copertura, convertiti in euro.",
             "", "| Coppia | Periodo | Netto | Passivo | T-bill | DSR zero | DSR DTB3 | Verdetto |",
             "|---|---|---:|---:|---:|---:|---:|---|"]
    for x in righe:
        t = x.get("tbill") or {}
        r = t or x
        f = x.get("finestre")
        periodo = f"{f[0]['dal']} / {f[-1]['al']}" if f else "n.d."
        testo.append(f"| {x['coppia']} | {periodo} | {pct(r.get('annuo'))} | "
                     f"{pct(r.get('annuo_pari_esposizione'))} | {pct(t.get('annuo_tasso'))} | "
                     f"{pct(x.get('dsr'))} | {pct(t.get('dsr'))} | "
                     f"{x['esito']} · {', '.join(x['motivi'])} |")
    testo += ["", "Yahoo Finance, chiusure rettificate ed EUR/USD. FRED, DTB3. "
              "DSR corretto sulle varianti stimabili delle due coppie, fuori dalla graduatoria generale. "
              "Senza DTB3 la cassa rende zero e il confronto monetario resta n.d. "
              "EXV4.DE copre tutta la salute europea, XPH la farmaceutica USA.", ""]
    return "\n".join(testo)
