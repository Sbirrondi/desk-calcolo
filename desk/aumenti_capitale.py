"""Comprare un'azione dell'area euro crollata quando i diritti del suo aumento di capitale si sono già staccati.

Regole scritte prima dei prezzi in `analisi/claude/2026-12-23-aumenti-capitale-regole.md` (repo privato). Elenco in
`config/aumenti_capitale.yaml`, prezzi Yahoo con dividendi, confronto con un ETF sullo Stoxx Europe 600. Ingressi: A =
chiusura del primo giorno senza diritti (principale), B = prima chiusura dopo la fine della sottoscrizione, C = dopo
l'annuncio dell'intenzione fino all'ultima chiusura con i diritti. Gira nelle Actions pubbliche (controllo.yml, modo
`aumenti_capitale`); i test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ELENCO = Path("config/aumenti_capitale.yaml")
FILE = Path("dati/backtest/aumenti_capitale.json")
COSTO = 0.008
ALIQUOTA = 0.26
CROLLO = 0.40
ANNO, STORIA_MIN = 252, 126
RIPIEGO_TERMINI = 5          # sedute prima dello stacco, se manca la data dei termini
ORIZZONTI = (63, 126, 252)
MIN_CASI, T_MIN, MAX_MANCANTI = 30, 3.0, 0.25
RITARDO_MAX = 7              # giorni tra la data dell'evento e la prima seduta con un prezzo
SALTO_SU, SALTO_GIU = 1.0, -0.6
FALLITE = {"fallita", "azzerata"}


def carica(file: Path = ELENCO) -> list[dict]:
    return yaml.safe_load(Path(file).read_text(encoding="utf-8"))


def casi(elenco: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """(casi con data, fallite di cui manca la data, altre senza data), tolti gli esclusi."""
    ok = [r for r in elenco if not r.get("escluso")]
    senza = [r for r in ok if not r["primo_giorno_senza_diritti"]]
    return ([r for r in ok if r["primo_giorno_senza_diritti"]], [r for r in senza if r["stato_oggi"] in FALLITE],
            [r for r in senza if r["stato_oggi"] not in FALLITE])


def _prima_seduta(s: pd.Series, giorno: str, dopo: bool = False) -> int | None:
    """Posizione della prima seduta dal giorno (o dopo il giorno); None se manca o è troppo lontana."""
    g = pd.Timestamp(giorno)
    k = int(s.index.searchsorted(g, side="right" if dopo else "left"))
    return k if k < len(s) and (s.index[k] - g).days <= RITARDO_MAX else None


def in_crisi(s: pd.Series, k: int) -> bool | None:
    """Chiusura k almeno il 40% sotto il massimo delle 252 sedute fino a k; None se la storia non basta."""
    if k < STORIA_MIN - 1:
        return None
    return bool(s.iloc[k] <= (1 - CROLLO) * s.iloc[max(0, k - ANNO + 1):k + 1].max())


def _ultima_prima(s: pd.Series, giorno: str) -> int:
    return int(s.index.searchsorted(pd.Timestamp(giorno), side="left")) - 1


def _indice(b: pd.Series, da: pd.Timestamp, a: pd.Timestamp) -> float | None:
    x, y = b.asof(da), b.asof(a)
    return float(y / x - 1) if x > 0 and y > 0 else None


def misura(s: pd.Series, b: pd.Series, da: int, a: int, stato: str, fine_dati: pd.Timestamp,
           costo: float = COSTO) -> dict | None:
    """Rendimento dalla seduta `da` alla `a`. Serie finita prima: ultima chiusura, −100% se fallita; None se l'orizzonte
    non è ancora maturato."""
    sparita = a >= len(s)
    if sparita and (fine_dati - s.index[-1]).days <= 30:
        return None
    fine = min(a, len(s) - 1)
    r = -1.0 if sparita and stato in FALLITE else float(s.iloc[fine] / s.iloc[da] - 1)
    rb = _indice(b, s.index[da], s.index[fine])
    if rb is None:
        return None
    netto = max(r - costo, -1.0)
    var = s.iloc[da:fine + 1].pct_change()
    return {"entrata": str(s.index[da].date()), "uscita": str(s.index[fine].date()), "rendimento": netto, "indice": rb,
            "eccesso": netto - rb, "sparita": sparita,
            "salto": bool((var > SALTO_SU).any() or (var < SALTO_GIU).any())}


def analizza(dat: list[dict], P: dict[str, pd.Series], b: pd.Series, costo: float = COSTO) -> dict:
    """Per ogni variante la lista delle operazioni; più i casi senza prezzi."""
    fine_dati = b.index[-1]
    out: dict = {"A": {h: [] for h in ORIZZONTI}, "B": {h: [] for h in ORIZZONTI}, "C": [], "senza_prezzi": []}
    for r in dat:
        s = P.get(r["simbolo_yahoo"]) if r["simbolo_yahoo"] else None
        k = _prima_seduta(s, r["primo_giorno_senza_diritti"]) if s is not None and len(s) else None
        t = None if k is None else _ultima_prima(s, r["data_termini"]) if r["data_termini"] else k - RIPIEGO_TERMINI
        crisi = None if t is None or t < 0 else in_crisi(s, min(t, k - 1))
        if crisi is None:
            out["senza_prezzi"].append(r)
            continue
        info = {"nome": r["nome"], "simbolo": r["simbolo_yahoo"], "paese": r["paese"], "crisi": crisi,
                "certezza": r["certezza_date"], "ripiego": not r["data_termini"]}
        for v, inizio in (("A", k), ("B", _prima_seduta(s, r["fine_sottoscrizione"], dopo=True)
                                     if r["fine_sottoscrizione"] else None)):
            for h in ORIZZONTI:
                m = misura(s, b, inizio, inizio + h, r["stato_oggi"], fine_dati, costo) if inizio is not None else None
                if m:
                    out[v][h].append({**info, **m})
        if r["data_intenzione"]:
            i, prima = _prima_seduta(s, r["data_intenzione"], dopo=True), _ultima_prima(s, r["data_intenzione"])
            c = in_crisi(s, prima) if prima >= 0 else None
            if i is not None and i < k - 1 and c is not None:
                m = misura(s, b, i, k - 1, r["stato_oggi"], fine_dati, costo)
                if m:
                    out["C"].append({**info, "crisi": c, **m})
    return out


def diagnosi(dat: list[dict], P: dict[str, pd.Series], b: pd.Series) -> list[dict]:
    """Controllo dei dati, non una variante: variazioni giornaliere da −2 a +3 sedute dallo stacco, per vedere se la
    rettifica dei diritti cade nel giorno sbagliato, e rendimento contro l'indice tra lo stacco e la fine della
    sottoscrizione (dalla chiusura del giorno dello stacco e da quella del giorno dopo)."""
    out = []
    for r in dat:
        s = P.get(r["simbolo_yahoo"]) if r["simbolo_yahoo"] else None
        k = _prima_seduta(s, r["primo_giorno_senza_diritti"]) if s is not None and len(s) else None
        if k is None or k < 3 or k + 3 >= len(s):
            continue
        var = s.pct_change()
        riga = {"nome": r["nome"], "giorno": str(s.index[k].date()),
                "variazioni": [round(float(var.iloc[k + j]), 3) for j in range(-2, 4)]}
        f = _prima_seduta(s, r["fine_sottoscrizione"], dopo=True) if r["fine_sottoscrizione"] else None
        if f is not None and f > k + 1:
            for nome, da in (("sottoscrizione", k), ("sottoscrizione_dal_giorno_dopo", k + 1)):
                rb = _indice(b, s.index[da], s.index[f])
                riga[nome] = None if rb is None else round(float(s.iloc[f] / s.iloc[da] - 1) - rb, 4)
        out.append(riga)
    return out


def sintesi(righe: list[dict]) -> dict:
    if len(righe) < 3:
        return {"casi": len(righe)}
    d = pd.DataFrame(righe)
    g = d.groupby(pd.PeriodIndex(d["entrata"], freq="Q"))["eccesso"].mean()
    sd = g.std(ddof=1) if len(g) > 2 else 0.0
    m, ecc = float(d["rendimento"].mean()), d["eccesso"].sort_values()
    return {"casi": len(d), "trimestri": len(g), "eccesso_medio": round(float(ecc.mean()), 4),
            "eccesso_mediano": round(float(ecc.median()), 4), "quota_sopra_indice": round(float((ecc > 0).mean()), 3),
            "t_per_trimestre": round(float(g.mean() / (sd / math.sqrt(len(g)))), 2) if sd > 0 else None,
            "rendimento_medio": round(m, 4), "dopo_tasse": round(m * (1 - ALIQUOTA) if m > 0 else m, 4),
            "indice_medio": round(float(d["indice"].mean()), 4),
            "eccesso_senza_3_migliori": round(float(ecc.iloc[:-3].mean()), 4) if len(ecc) > 3 else None,
            "quota_perdita_oltre_50": round(float((d["rendimento"] <= -0.5).mean()), 3)}


def conti_spariti(righe: list[dict], senza: list[dict], fallite: list[dict], costo: float = COSTO) -> dict:
    """Secondo conto: senza prezzi fallite a −100%, le altre pari all'indice. Terzo: tutte a −100%."""
    ecc = [r["eccesso"] for r in righe]
    if not ecc:
        return {}
    ib = float(np.mean([r["indice"] for r in righe]))
    morte = sum(r["stato_oggi"] in FALLITE for r in senza) + len(fallite)
    vive = len(senza) + len(fallite) - morte
    n = len(ecc) + morte + vive
    return {"solo_con_prezzi": round(float(np.mean(ecc)), 4),
            "fallite_a_zero": round((sum(ecc) + morte * (-1 - ib) - vive * costo) / n, 4),
            "tutte_a_zero": round((sum(ecc) + (morte + vive) * (-1 - ib)) / n, 4),
            "fallite_senza_prezzi": morte, "altre_senza_prezzi": vive}


def verdetto(s: dict, conti: dict, quota_mancanti: float) -> str:
    if s["casi"] < MIN_CASI:
        return "non decidibile: meno di 30 casi"
    if quota_mancanti > MAX_MANCANTI:
        return "non decidibile: mancano i prezzi di oltre un quarto dei casi"
    if (conti["solo_con_prezzi"] > 0) != (conti["fallite_a_zero"] > 0):
        return "non decidibile: il segno dipende dalle società sparite"
    if (s["eccesso_medio"] > 0 and (s["t_per_trimestre"] or 0) >= T_MIN and s["dopo_tasse"] > s["indice_medio"]
            and s["eccesso_senza_3_migliori"] > 0 and conti["fallite_a_zero"] > 0):
        return "passa"
    return "bocciata"


def risultato(elenco: list[dict], P: dict[str, pd.Series], b: pd.Series) -> dict:
    dat, fallite, altre = casi(elenco)
    a = analizza(dat, P, b)
    crisi = lambda rr: [r for r in rr if r["crisi"]]  # noqa: E731
    mancanti = len(a["senza_prezzi"]) + len(fallite)
    quota = mancanti / (len(dat) + len(fallite))
    base = crisi(a["A"][252])
    s, conti = sintesi(base), conti_spariti(base, a["senza_prezzi"], fallite)
    doppi = analizza(dat, P, b, 2 * COSTO)
    return {"casi_con_data": len(dat), "fallite_senza_data": len(fallite), "altre_senza_data": len(altre),
            "senza_prezzi": [r["nome"] for r in a["senza_prezzi"]], "quota_mancanti": round(quota, 3),
            "verdetto": verdetto(s, conti, quota), "principale_A_252": s, "conti_spariti": conti,
            "varianti_in_crisi": {**{f"{v}_{h}": sintesi(crisi(a[v][h])) for v in "AB" for h in ORIZZONTI},
                                  "C": sintesi(crisi(a["C"]))},
            "non_in_crisi": {**{f"A_{h}": sintesi([r for r in a["A"][h] if not r["crisi"]]) for h in ORIZZONTI},
                             "C": sintesi([r for r in a["C"] if not r["crisi"]])},
            "controlli_A_252": {
                "costi_doppi": sintesi(crisi(doppi["A"][252])),
                "senza_date_a_memoria": sintesi([r for r in base if r["certezza"] != "memoria"]),
                "senza_termini_di_ripiego": sintesi([r for r in base if not r["ripiego"]]),
                "senza_salti_sospetti": sintesi([r for r in base if not r["salto"]]),
                "2009_2015": sintesi([r for r in base if r["entrata"] < "2016"]),
                "2016_2025": sintesi([r for r in base if r["entrata"] >= "2016"])},
            "operazioni_A_252": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
                                 for r in sorted(a["A"][252], key=lambda r: r["entrata"])]}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import yfinance as yf

    from .backtest import cambio_yahoo

    def serie(t: str) -> pd.Series:
        for _ in range(3):
            try:
                x = yf.download(t, start="2007-06-01", auto_adjust=True, progress=False)
                x = cambio_yahoo(t, x.droplevel(1, axis=1) if isinstance(x.columns, pd.MultiIndex) else x)["Close"].dropna()
                if len(x):
                    x.index = pd.DatetimeIndex(x.index).tz_localize(None)
                    return x[x > 0]
            except Exception as e:
                print(t, "errore", e)
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))

    elenco = carica()
    b = serie("EXSA.DE")
    if not len(b) or b.index[0] > pd.Timestamp("2009-02-01"):
        print("EXSA.DE parte da", b.index[0] if len(b) else None, "uso XSX6.DE")
        b = serie("XSX6.DE")
    P = {t: serie(t) for t in sorted({r["simbolo_yahoo"] for r in elenco if r["simbolo_yahoo"]})}
    fx = serie("EURUSD=X")
    for r in elenco:
        if r.get("valuta") == "USD":
            s = P[r["simbolo_yahoo"]]
            P[r["simbolo_yahoo"]] = s / fx.reindex(s.index, method="ffill")
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"),
           "indice_dal": str(b.index[0].date()), "indice_salto_massimo": round(float(b.pct_change().abs().max()), 3),
           "serie_dal": {t: str(s.index[0].date()) if len(s) else None for t, s in P.items()}, **risultato(elenco, P, b),
           "diagnosi": diagnosi(casi(elenco)[0], P, b)}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in out.items() if k not in ("operazioni_A_252", "serie_dal", "diagnosi")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":  # pragma: no cover
    main()
