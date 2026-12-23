"""H3: vendite forzate dopo uno spin-off, misurate contro SPY (23/12/2026).

Regole scritte prima in `analisi/claude/2026-12-23-piccoli-lotti-regole.md` (repo privato), ipotesi H3: acquisto alla
chiusura della 20ª seduta di scambio della società separata, vendita alla 120ª, contro SPY, costi di
2 × (1 $ + 5 punti base) su 1.000 $. Bocciata se, su almeno 40 eventi, l'eccesso medio dopo i costi non è positivo
con t ≥ 3 (t raggruppato per mese di inizio, perché gli spin-off arrivano a ondate).

Elenco: Form 10-12B su EDGAR 2015-2025 (ricerca full-text, letta a mano il 23/12/2026), solo le società separate
con un simbolo vivo su Yahoo. Quelle comprate o fallite dopo non hanno prezzi: il campione pende verso chi è
sopravvissuto (errore a favore). Un simbolo con prezzi più vecchi di 3 mesi prima del deposito (simbolo riusato) è
escluso. I test usano dati finti."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

FILE = Path("dati/backtest/spin_off.json")
COSTO = 2 * (1.0 / 1000.0 + 0.0005)
ENTRATA = 20
USCITA = 120
MIN_EVENTI = 40
T_MIN = 3.0

# (simbolo Yahoo, primo deposito del Form 10-12B)
EVENTI = [
    ("UNIT", "2015-02-10"), ("CABO", "2015-02-27"), ("FCPT", "2015-08-11"), ("PJT", "2015-03-04"),
    ("BW", "2015-03-16"), ("AC", "2015-05-12"), ("NXRT", "2015-01-09"), ("PYPL", "2015-05-14"),
    ("ASIX", "2016-05-12"), ("PK", "2016-06-02"), ("HGV", "2016-06-02"), ("ADNT", "2016-08-16"),
    ("CNDT", "2016-06-30"), ("VREX", "2016-10-11"), ("INSW", "2016-07-15"), ("SMHI", "2016-12-14"),
    ("JBGS", "2017-01-24"), ("CARS", "2017-02-03"), ("BHF", "2017-04-18"), ("NVT", "2017-10-30"),
    ("REZI", "2018-08-23"), ("KLXE", "2018-07-25"), ("WH", "2018-03-19"), ("GTX", "2018-08-23"),
    ("RDVT", "2018-02-28"), ("ACA", "2018-05-15"), ("FTDR", "2018-08-01"), ("AMTB", "2018-06-15"),
    ("FOXA", "2019-01-07"), ("CYCN", "2019-01-28"), ("DOW", "2019-02-12"), ("CTVA", "2019-03-19"),
    ("KTB", "2019-04-01"), ("PNTG", "2019-05-06"), ("MDIA", "2019-08-13"), ("CRNC", "2019-08-21"),
    ("OTIS", "2020-02-07"), ("CARR", "2020-02-07"), ("LNSR", "2020-08-26"), ("CNXC", "2020-09-08"),
    ("SPHR", "2020-03-06"), ("VNT", "2020-09-01"), ("AOUT", "2020-07-02"),
    ("DTM", "2021-05-07"), ("KD", "2021-09-28"), ("CCSI", "2021-08-18"), ("GXO", "2021-06-09"),
    ("OGN", "2021-03-17"), ("EMBC", "2021-12-21"), ("SLVM", "2021-08-09"), ("NABL", "2021-03-29"),
    ("VSCO", "2021-06-21"), ("ONL", "2021-10-04"), ("CEG", "2021-12-08"), ("DOUG", "2021-11-10"),
    ("JXN", "2021-03-22"),
    ("GEHC", "2022-10-11"), ("ESAB", "2022-02-22"), ("MPTI", "2022-05-11"), ("FIP", "2022-04-29"),
    ("VTS", "2022-10-31"), ("XPER", "2022-08-26"), ("FG", "2022-08-31"), ("BHVN", "2022-08-10"),
    ("MBC", "2022-11-15"), ("ZIMV", "2022-01-21"), ("STHO", "2022-12-16"), ("EHAB", "2022-05-25"),
    ("CR", "2022-12-15"), ("RXO", "2022-09-28"), ("SGD", "2022-12-23"),
    ("MSGE", "2023-02-16"), ("PHIN", "2023-05-18"), ("VLTO", "2023-08-03"), ("WS", "2023-11-13"),
    ("KNF", "2023-04-07"), ("NATL", "2023-06-26"), ("VSTS", "2023-08-15"), ("MURA", "2023-10-10"),
    ("NLOP", "2023-09-21"),
    ("SNDK", "2024-11-25"), ("GEV", "2024-02-15"), ("TWNP", "2024-11-01"), ("GRAL", "2024-05-06"),
    ("SUNS", "2024-02-22"), ("SEG", "2024-07-12"), ("INBX", "2024-04-25"), ("SOLV", "2024-02-20"),
    ("ECG", "2024-09-12"), ("CURB", "2024-09-03"),
    ("SOLS", "2025-08-21"), ("AMRZ", "2025-02-28"), ("VSNT", "2025-09-18"), ("RHLD", "2025-01-24"),
    ("RAL", "2025-05-05"), ("Q", "2025-04-24"),
]


def esito(prezzi: pd.Series, spy: pd.Series, deposito: pd.Timestamp) -> dict:
    s = prezzi.dropna()
    if s.empty:
        return {"fatto": False, "motivo": "nessun prezzo"}
    if s.index[0] < deposito - pd.Timedelta(days=90):
        return {"fatto": False, "motivo": "simbolo con prezzi prima dello spin-off"}
    if s.index[0] > deposito + pd.Timedelta(days=730):
        return {"fatto": False, "motivo": "primo prezzo oltre 2 anni dal deposito"}
    if len(s) <= USCITA:
        return {"fatto": False, "motivo": "meno di 120 sedute"}
    t0, t1 = s.index[ENTRATA - 1], s.index[USCITA - 1]
    sp = spy.dropna()
    if t0 not in sp.index or t1 not in sp.index:
        return {"fatto": False, "motivo": "SPY senza prezzo nel giorno"}
    r = float(s[t1] / s[t0] - 1)
    rs = float(sp[t1] / sp[t0] - 1)
    return {"fatto": True, "primo_giorno": str(s.index[0].date()), "giorno": str(t0.date()),
            "rendimento": round(r, 5), "spy": round(rs, 5), "eccesso": round(r - rs - COSTO, 5)}


def sintesi(righe: list[dict]) -> dict:
    fatti = [r for r in righe if r.get("fatto")]
    if not fatti:
        return {"eventi": 0, "verdetto": "eventi insufficienti"}
    d = pd.DataFrame(fatti)
    per_mese = d.groupby(d["giorno"].str[:7])["eccesso"].mean()
    n = len(per_mese)
    t = float(per_mese.mean() / (per_mese.std(ddof=1) / math.sqrt(n))) if n > 2 else float("nan")
    media = float(d["eccesso"].mean())
    if len(d) < MIN_EVENTI:
        v = "eventi insufficienti"
    elif media > 0 and t >= T_MIN:
        v = "passa"
    else:
        v = "bocciata"
    return {"eventi": int(len(d)), "mesi": int(n), "eccesso_medio": round(media, 5),
            "eccesso_mediano": round(float(d["eccesso"].median()), 5), "t_per_mese": round(t, 2),
            "quota_positivi": round(float((d["eccesso"] > 0).mean()), 3), "verdetto": v}


def main() -> None:  # pragma: no cover - rete, gira nelle Actions pubbliche
    import yfinance as yf
    simboli = sorted({t for t, _ in EVENTI} | {"SPY"})
    h = yf.download(simboli, start="2014-06-01", auto_adjust=True, progress=False, threads=True)["Close"]
    h.index = pd.DatetimeIndex(h.index).tz_localize(None)
    spy = h["SPY"]
    righe = []
    for t, dep in EVENTI:
        p = h[t] if t in h else pd.Series(dtype=float)
        righe.append({"ticker": t, "deposito": dep, **esito(p, spy, pd.Timestamp(dep))})
    out = {"generato": pd.Timestamp.now("UTC").strftime("%Y-%m-%d %H:%M UTC"), "candidati": len(EVENTI),
           "sintesi": sintesi(righe), "eventi": righe}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(out["sintesi"])


if __name__ == "__main__":  # pragma: no cover
    main()
