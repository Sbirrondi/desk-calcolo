"""B-051. Forza relativa degli ETF della salute e delle farmaceutiche europee, in euro."""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from .config import Config
from .pagella_sensori import prezzi_yahoo

ETF = ("XBI", "IBB", "XLV", "XPH", "EXV4.DE")
FARMACI = ("NOVO-B.CO", "ROG.SW", "NOVN.SW", "SAN.PA", "GSK.L", "AZN.L")
RIFERIMENTI = ("SPY", "^STOXX")
FINESTRE = (20, 60, 120)
# Yahoo esprime i cambi in unità di valuta locale per un euro.
CAMBIO = {
    **dict.fromkeys(("XBI", "IBB", "XLV", "XPH", "SPY"), "EURUSD=X"),
    "NOVO-B.CO": "EURDKK=X", "ROG.SW": "EURCHF=X", "ROP.SW": "EURCHF=X", "NOVN.SW": "EURCHF=X",
    "GSK.L": "EURGBP=X", "AZN.L": "EURGBP=X",
}
SIMBOLI = ETF + FARMACI + RIFERIMENTI + tuple(dict.fromkeys(CAMBIO.values()))


def scarica(oggi: date) -> dict[str, pd.Series]:  # pragma: no cover - solo nelle Actions
    dati = prezzi_yahoo([*SIMBOLI, "ROP.SW"], oggi - timedelta(days=450))
    return {t: pd.Series(v, dtype=float) for t, v in dati.items()}


def in_euro(prezzi: dict[str, pd.Series]) -> dict[str, pd.Series]:
    """Usa esclusivamente prezzi e cambi dello stesso giorno, anche per il banco."""
    pulite = {}
    for ticker, valori in prezzi.items():
        s = pd.Series(valori, dtype=float).copy()
        s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
        if s.index.has_duplicates:
            raise ValueError(f"{ticker} ha più prezzi per seduta")
        pulite[ticker] = s[np.isfinite(s) & (s > 0) & (s.index.day_of_week < 5)].sort_index()
    risultato = {}
    for t in ETF + FARMACI + RIFERIMENTI + ("ROP.SW",):
        if t not in pulite:
            continue
        s = pulite[t]
        if t in CAMBIO:
            if CAMBIO[t] not in pulite:
                continue
            if t in ("GSK.L", "AZN.L"):  # pence di Londra → sterline
                s = s / 100
            s = (s / pulite[CAMBIO[t]]).dropna()
        if not s.empty:
            risultato[t] = s
    return risultato


def _variazioni(rapporto: pd.Series) -> dict[int, float | None]:
    return {n: float(rapporto.iloc[-1] / rapporto.iloc[-n - 1] - 1) if len(rapporto) > n else None
            for n in FINESTRE}


def misura(prezzi: dict[str, pd.Series], oggi: date) -> dict:
    """Un rapporto richiede due prezzi con la stessa data di chiusura."""
    tabella = pd.DataFrame(in_euro(prezzi)).sort_index()
    if tabella.empty:
        raise ValueError("Mancano chiusure convertibili in euro")
    # Una fonte ferma non deve spostare indietro l'intero pannello.
    prima, ieri = oggi - timedelta(days=7), oggi - timedelta(days=1)
    recenti = tabella.loc[str(prima):str(ieri)].dropna(axis=1, how="all")
    # Una sola serie per Roche, anche se Yahoo restituisce entrambi i simboli.
    # Sostituiamo l'intera colonna per non creare rendimenti tra titoli diversi.
    sostituzioni = {}
    if "ROP.SW" in recenti and "ROG.SW" not in recenti:
        tabella["ROG.SW"] = tabella["ROP.SW"]
        recenti = recenti.rename(columns={"ROP.SW": "ROG.SW"})
        sostituzioni["ROG.SW"] = "ROP.SW"
    else:
        recenti = recenti.drop(columns="ROP.SW", errors="ignore")
    comuni = recenti.dropna().index
    if comuni.empty or not set(recenti).intersection(ETF + FARMACI):
        raise ValueError("Mancano chiusure comuni recenti per la lente sulla salute")
    al = comuni[-1]
    tabella = tabella.loc[:al, recenti.columns].reindex(columns=ETF + FARMACI + RIFERIMENTI)
    titoli = {}
    for t in ETF + FARMACI:
        s = tabella[t].dropna()
        if s.empty:
            continue
        titoli[t] = {
            "euro": float(s.iloc[-1]),
            "dal_massimo": float(s.iloc[-1] / s.tail(252).max() - 1) if len(s) >= 252 else None,
            **{rif: _variazioni((s / tabella[rif]).dropna()) for rif in RIFERIMENTI},
        }

    rapporto = (tabella["XBI"] / tabella["IBB"]).dropna()
    farmaci = tabella[list(FARMACI)].dropna(axis=1, how="all").dropna()
    dispersione = {}
    for n in FINESTRE:
        if farmaci.shape[1] >= 2 and len(farmaci) > n:
            rendimenti = farmaci.iloc[-1] / farmaci.iloc[-n - 1] - 1
            dispersione[n] = float(rendimenti.std(ddof=0))
        else:
            dispersione[n] = None
    return {"data": oggi, "al": al.date(), "titoli": titoli, "mancanti": [t for t in tabella if t not in recenti],
            "sostituzioni": sostituzioni,
            "rapporto": float(rapporto.iloc[-1]) if len(rapporto) else None,
            "variazione": _variazioni(rapporto), "dispersione": dispersione, "n_farmaci": farmaci.shape[1]}


def _fmt(numero, formato="+.1%"):
    return "n.d." if numero is None else format(numero, formato).replace(".", ",")


def in_markdown(esito: dict) -> str:
    righe = ["# Salute · ETF settoriali e farmaceutiche europee", "",
             f"Chiusura comune del **{esito['al']}** · Elaborazione del {esito['data']} · Valori in euro.", ""]
    if esito["mancanti"]:
        righe += ["Dati o cambi mancanti per " + ", ".join(esito["mancanti"]) + ".", ""]
    if "ROG.SW" in esito["sostituzioni"]:
        righe += ["Per Roche manca una chiusura recente di ROG.SW. Per tutte le finestre uso la sola serie "
                  "ROP.SW di Roche Holding AG in franchi svizzeri, convertita in euro.", ""]
    righe += [f"**XBI/IBB** {_fmt(esito['rapporto'], '.3f')}. Se il rapporto sale, XBI, che dà più spazio "
              "alle biotech piccole, guadagna terreno su IBB. È un indizio di maggiore propensione al rischio.", "",
              "| Misura | 20 sedute | 60 sedute | 120 sedute |", "|---|---:|---:|---:|",
              "| Variazione XBI/IBB | " + " | ".join(_fmt(esito["variazione"][n]) for n in FINESTRE) + " |",
              f"| Dispersione farmaceutiche ({esito['n_farmaci']}/6) | " + " | ".join(
                  _fmt(esito["dispersione"][n], ".1%") for n in FINESTRE) + " |", "",
              "La dispersione è la deviazione standard dei rendimenti in euro tra le società disponibili. "
              "Un valore elevato indica differenze ampie tra le singole società.", "",
              "## Forza relativa in euro", "",
              "Un valore positivo indica che il titolo ha battuto il riferimento nelle sedute comuni indicate. "
              "SPY e STOXX 600 servono solo per il confronto.", ""]
    for nome, gruppo in (("ETF di settore", ETF), ("Farmaceutiche europee", FARMACI)):
        righe += [f"### {nome}", "",
                  "| Titolo | € | Dal massimo | SPY 20 | 60 | 120 | STOXX 600 20 | 60 | 120 |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for t in gruppo:
            voce = esito["titoli"].get(t, {})
            celle = [esito["sostituzioni"].get(t, t), _fmt(voce.get("euro"), ".2f"), _fmt(voce.get("dal_massimo"))]
            celle += [_fmt(voce.get(rif, {}).get(n)) for rif in RIFERIMENTI for n in FINESTRE]
            righe.append("| " + " | ".join(celle) + " |")
        righe.append("")
    righe += ["Fonte Yahoo Finance. Chiusure rettificate e cambi della stessa data, senza copertura valutaria. "
              "Lo STOXX 600 (^STOXX) è un indice di prezzo e non reinveste i dividendi. "
              "Il massimo usa le ultime 252 chiusure in euro. La forza relativa misura la variazione "
              "del rapporto fra titolo e riferimento. Dove manca lo storico si legge n.d.", ""]
    return "\n".join(righe)


def esegui(config: Config, oggi: date | None = None, prezzi: dict | None = None, scrivi: bool = True) -> str:
    oggi = oggi or date.today()
    testo = in_markdown(misura(scarica(oggi) if prezzi is None else prezzi, oggi))
    if scrivi:
        cartella = config.cartella_dati / "settori"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "salute.md").write_text(testo, encoding="utf-8")
    return testo
