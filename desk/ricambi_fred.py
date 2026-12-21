"""Fonti di ricambio per FRED: stesse serie (o equivalenti dichiarati) da fonti ufficiali gratuite, senza chiave.

Il 20/12/2026 FRED ha cominciato a rispondere 403 a tutte le richieste dalle Actions. Qui le serie che il desk usa
di più si prendono altrove quando FRED non le dà, con il nome della fonte accanto a ogni serie:

- **Tesoro USA** (CSV della curva giornaliera): DGS3MO, DGS2, DGS5, DGS10, DGS30 e le inclinazioni T10Y2Y e T10Y3M
  calcolate; curva reale: DFII10; breakeven T5YIE e T10YIE = nominale meno reale (stessa definizione di FRED);
- **Fed di New York** (API dei tassi di riferimento): SOFR; forchetta dei Fed funds DFEDTARL e DFEDTARU dai campi
  targetRateFrom/targetRateTo dell'EFFR;
- **Fed di Chicago**: NFCI (CSV settimanale);
- **Banca dei Regolamenti Internazionali** (SDMX, dataset WS_CBPOL): tassi ufficiali giornalieri delle banche
  centrali, codici `CBPOL_<paese>` (GB, JP, CH, AU, CA, US, XM). Non sono su FRED: si leggono solo da qui.

- **BLS** (API pubblica v1, senza chiave): CPI e CPI core, PPI di domanda finale e core, occupati non agricoli,
  disoccupazione, per le sorprese dei dati (stesse serie destagionalizzate di FRED);
- **dollaro ampio stimato** (DTWEXBGS): media geometrica del dollaro contro le valute dell'indice ampio della Fed che la
  BCE pubblica, con i pesi ufficiali H.10 2026 riscalati; livello 100 al primo giorno, conta la variazione.

Con la variabile d'ambiente `FRED_API_KEY` (chiave gratuita di FRED, segreto del repository) le serie mancanti si
chiedono prima all'API ufficiale di FRED (api.stlouisfed.org), che copre tutto, spread compresi.

Restano senza ricambio: spread ICE BofA (BAMLH0A0HYM2, BAMLC0A0CM, licenza solo FRED), stress St. Louis (STLFSI4),
vendite al dettaglio (Census), PCE core (BEA, chiave) e produzione industriale (Fed G.17).
"""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import date, datetime
from typing import Callable, Iterable

from . import macro_sensori as ms

TESORO = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
          "{anno}/all?type={tipo}&field_tdr_date_value={anno}&page&_format=csv")
NYFED = "https://markets.newyorkfed.org/api/rates/{tipo}/last/{n}.json"
NFCI_CSV = "https://www.chicagofed.org/-/media/publications/nfci/nfci-data-series-csv.csv"
BRI = ("https://stats.bis.org/api/v1/data/WS_CBPOL/D.{aree}/all?startPeriod={inizio}&format=csv",
       "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.{aree}?startPeriod={inizio}&format=csv")

NOMINALI = {"DGS3MO": "3 mo", "DGS2": "2 yr", "DGS5": "5 yr", "DGS10": "10 yr", "DGS30": "30 yr"}
REALI = {"DFII5": "5 yr", "DFII10": "10 yr"}
DIFFERENZE = {"T10Y2Y": ("DGS10", "DGS2"), "T10Y3M": ("DGS10", "DGS3MO"),
              "T5YIE": ("DGS5", "DFII5"), "T10YIE": ("DGS10", "DFII10")}
NYFED_CODICI = {"SOFR": ("secured/sofr", "percentRate"), "DFEDTARL": ("unsecured/effr", "targetRateFrom"),
                "DFEDTARU": ("unsecured/effr", "targetRateTo"), "EFFR": ("unsecured/effr", "percentRate")}
PREFISSO_BRI = "CBPOL_"
FRED_API = ("https://api.stlouisfed.org/fred/series/observations?series_id={serie}&observation_start={inizio}"
            "&file_type=json&api_key={chiave}")
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/{serie}"
BLS_CODICI = {"CPIAUCSL": "CUSR0000SA0", "CPILFESL": "CUSR0000SA0L1E", "PPIFIS": "WPSFD4", "PPICOR": "WPSFD4131",
              "PAYEMS": "CES0000000001", "UNRATE": "LNS14000000"}
BCE_CAMBI = "https://data-api.ecb.europa.eu/service/data/EXR/D.{valute}.EUR.SP00.A?startPeriod={inizio}&format=csvdata"
# Pesi del commercio totale dell'indice ampio del dollaro, Fed H.10, anno 2026 (pubblicati il 2/2/2026,
# https://www.federalreserve.gov/Releases/H10/weights/), solo le valute che la BCE pubblica; si riscalano a 1.
PESI_DOLLARO_AMPIO = {"EUR": 21.007, "MXN": 14.801, "CAD": 12.769, "CNY": 10.891, "GBP": 5.246, "JPY": 5.182,
                      "KRW": 3.621, "INR": 3.351, "CHF": 2.975, "SGD": 2.212, "BRL": 1.889, "MYR": 1.439,
                      "AUD": 1.436, "THB": 1.426, "HKD": 1.070, "ILS": 0.874, "IDR": 0.688, "SEK": 0.624,
                      "PHP": 0.621}
FONTE = {**{c: "Tesoro USA" for c in [*NOMINALI, *REALI, *DIFFERENZE]}, **{c: "Fed di New York" for c in NYFED_CODICI},
         **{c: "BLS" for c in BLS_CODICI}, "NFCI": "Fed di Chicago",
         "DTWEXBGS": "stima del desk da cambi BCE e pesi Fed H.10"}
MASSIMO_GIORNI = {"NFCI": 21, **{c: 75 for c in BLS_CODICI}}  # oltre, il ricambio non si usa (giornaliere 10, BRI 30)


def _data(testo: str) -> date:
    testo = testo.strip()[:10]
    for formato in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(testo, formato).date()
        except ValueError:
            continue
    raise ValueError(testo)


def _righe(testo: str) -> list[dict]:
    """CSV con intestazioni normalizzate: minuscole, senza spazi ai lati e senza la parte dopo «:» (SDMX)."""
    lettore = csv.reader(io.StringIO(testo.lstrip("\ufeff")))
    teste = [h.split(":")[0].strip().lower() for h in next(lettore, [])]
    return [dict(zip(teste, r)) for r in lettore]


def leggi_tesoro(testo: str, colonne: dict[str, str]) -> dict[str, dict[date, float]]:
    uscita: dict[str, dict[date, float]] = {c: {} for c in colonne}
    for r in _righe(testo):
        try:
            g = _data(r.get("date", ""))
        except ValueError:
            continue
        for codice, colonna in colonne.items():
            try:
                uscita[codice][g] = float(r[colonna])
            except (KeyError, ValueError, TypeError):
                continue
    return uscita


def leggi_nyfed(testo: str, campo: str) -> dict[date, float]:
    serie = {}
    for r in (json.loads(testo) or {}).get("refRates") or []:
        try:
            serie[date.fromisoformat(r["effectiveDate"][:10])] = float(r[campo])
        except (KeyError, ValueError, TypeError):
            continue
    return serie


def leggi_nfci(testo: str) -> dict[date, float]:
    serie = {}
    for r in _righe(testo):
        try:
            g = _data(r.get("friday_of_week") or r.get("date") or "")
            serie[g] = float(r["nfci"])
        except (KeyError, ValueError, TypeError):
            continue
    return serie


def leggi_bri(testo: str) -> dict[str, dict[date, float]]:
    """SDMX-CSV della BRI: REF_AREA, TIME_PERIOD, OBS_VALUE -> {CBPOL_<area>: serie}."""
    uscita: dict[str, dict[date, float]] = {}
    for r in _righe(testo):
        try:
            uscita.setdefault(PREFISSO_BRI + r["ref_area"], {})[_data(r["time_period"])] = float(r["obs_value"])
        except (KeyError, ValueError, TypeError):
            continue
    return uscita


def leggi_fred_api(testo: str) -> dict[date, float]:
    serie = {}
    for r in (json.loads(testo) or {}).get("observations") or []:
        try:
            serie[date.fromisoformat(r["date"])] = float(r["value"])
        except (KeyError, ValueError, TypeError):
            continue  # «.» = valore mancante
    return serie


def scarica_fred_api(codici: Iterable[str], inizio: date, chiave: str,
                     http: Callable[[str], str] = ms._http) -> tuple[dict, dict]:
    dati, errori = {}, {}
    for c in codici:
        try:
            s = leggi_fred_api(http(FRED_API.format(serie=c, inizio=inizio.isoformat(), chiave=chiave)))
            if s:
                dati[c] = s
        except Exception as e:  # noqa: BLE001
            errori[f"FRED API ({c})"] = f"{type(e).__name__}"  # mai il messaggio: l'URL contiene la chiave
    return dati, errori


def leggi_bls(testo: str) -> dict[date, float]:
    """Risposta JSON della BLS v1: Results.series[0].data con year, period «M01»..«M12» (M13 = media annua, saltata)."""
    d = json.loads(testo) or {}
    if d.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS: {d.get('status')} {'; '.join(d.get('message') or [])}"[:200])
    serie = {}
    for s in (d.get("Results") or {}).get("series") or []:
        for r in s.get("data") or []:
            try:
                mese = int(str(r["period"]).lstrip("M"))
                if 1 <= mese <= 12:
                    serie[date(int(r["year"]), mese, 1)] = float(r["value"])
            except (KeyError, ValueError, TypeError):
                continue
    return serie


def dollaro_ampio(cambi: dict[str, dict[date, float]], pesi: dict[str, float] = PESI_DOLLARO_AMPIO) -> dict[date, float]:
    """Indice geometrico del dollaro (100 al primo giorno comune): sale quando il dollaro si rafforza. I cambi BCE
    sono unità per 1 euro: unità di X per 1 dollaro = EURX / EURUSD; euro per 1 dollaro = 1 / EURUSD."""
    import math

    usd = cambi.get("USD") or {}
    valute = [v for v in pesi if v == "EUR" or cambi.get(v)]
    giorni = sorted(set(usd).intersection(*(cambi[v].keys() for v in valute if v != "EUR")))
    if not giorni:
        return {}
    totale = sum(pesi[v] for v in valute)

    def per_dollaro(v, g):
        return 1 / usd[g] if v == "EUR" else cambi[v][g] / usd[g]
    base = {v: per_dollaro(v, giorni[0]) for v in valute}
    return {g: round(100 * math.exp(sum(pesi[v] / totale * math.log(per_dollaro(v, g) / base[v]) for v in valute)), 3)
            for g in giorni}


def _anni(inizio: date, oggi: date) -> list[int]:
    return list(range(inizio.year, oggi.year + 1))


def scarica_ricambi(codici: Iterable[str], inizio: date, http: Callable[[str], str] = ms._http,
                    oggi: date | None = None) -> tuple[dict, dict, dict]:
    """Solo i gruppi che servono ai codici chiesti. Ritorna (dati, fonti, errori)."""
    oggi = oggi or date.today()
    codici = set(codici)
    dati: dict[str, dict[date, float]] = {}
    fonti: dict[str, str] = {}
    errori: dict[str, str] = {}

    def errore(gruppo, e):
        errori[gruppo] = f"{type(e).__name__}: {e}"[:200]

    servono_nom = {c for c in codici if c in NOMINALI or c in DIFFERENZE}
    servono_real = {c for c in codici if c in REALI or c in ("T5YIE", "T10YIE")}
    tesoro: dict[str, dict[date, float]] = {}
    for tipo, colonne, serve in (("daily_treasury_yield_curve", NOMINALI, servono_nom),
                                 ("daily_treasury_real_yield_curve", REALI, servono_real)):
        if not serve:
            continue
        try:
            for anno in _anni(inizio, oggi):
                for c, s in leggi_tesoro(http(TESORO.format(anno=anno, tipo=tipo)), colonne).items():
                    tesoro.setdefault(c, {}).update(s)
        except Exception as e:  # noqa: BLE001
            errore(f"Tesoro USA ({tipo})", e)
    for c in codici:
        if c in NOMINALI or c in REALI:
            s = {g: v for g, v in (tesoro.get(c) or {}).items() if g >= inizio}
            if s:
                dati[c] = s
        elif c in DIFFERENZE:
            a, b = (tesoro.get(x) or {} for x in DIFFERENZE[c])
            s = {g: round(a[g] - b[g], 4) for g in a.keys() & b.keys() if g >= inizio}
            if s:
                dati[c] = s

    n = min(1000, (oggi - inizio).days * 5 // 7 + 10)
    scaricati: dict[str, str] = {}
    for c in sorted(codici & set(NYFED_CODICI)):
        tipo, campo = NYFED_CODICI[c]
        try:
            if tipo not in scaricati:
                scaricati[tipo] = http(NYFED.format(tipo=tipo, n=n))
            s = {g: v for g, v in leggi_nyfed(scaricati[tipo], campo).items() if g >= inizio}
            if s:
                dati[c] = s
        except Exception as e:  # noqa: BLE001
            errore(f"Fed di New York ({tipo})", e)

    if "NFCI" in codici:
        try:
            s = {g: v for g, v in leggi_nfci(http(NFCI_CSV)).items() if g >= inizio}
            if s:
                dati["NFCI"] = s
        except Exception as e:  # noqa: BLE001
            errore("Fed di Chicago (NFCI)", e)

    for c in sorted(codici & set(BLS_CODICI)):
        try:
            s = {g: v for g, v in leggi_bls(http(BLS.format(serie=BLS_CODICI[c]))).items() if g >= inizio}
            if s:
                dati[c] = s
        except Exception as e:  # noqa: BLE001
            errore(f"BLS ({c})", e)

    if "DTWEXBGS" in codici:
        try:
            from .agente_fx import leggi_cambi_bce

            valute = "+".join(["USD", *(v for v in PESI_DOLLARO_AMPIO if v != "EUR")])
            s = dollaro_ampio(leggi_cambi_bce(http(BCE_CAMBI.format(valute=valute, inizio=inizio.isoformat()))))
            if s:
                dati["DTWEXBGS"] = s
        except Exception as e:  # noqa: BLE001
            errore("dollaro ampio stimato (cambi BCE)", e)

    aree = sorted(c[len(PREFISSO_BRI):] for c in codici if c.startswith(PREFISSO_BRI))
    if aree:
        ultimo_errore = None
        for url in BRI:
            try:
                letti = leggi_bri(http(url.format(aree="+".join(aree), inizio=inizio.isoformat())))
            except Exception as e:  # noqa: BLE001
                ultimo_errore = e
                continue
            if letti:
                for c, s in letti.items():
                    if c in codici:
                        dati[c], fonti[c] = s, "BRI"
                ultimo_errore = None
                break
        if ultimo_errore is not None:
            errore("BRI (tassi ufficiali)", ultimo_errore)
        elif not any(c.startswith(PREFISSO_BRI) for c in dati):
            errori["BRI (tassi ufficiali)"] = "nessuna serie nella risposta"

    for c in list(dati):
        ultimo = max(dati[c])
        if (oggi - ultimo).days > MASSIMO_GIORNI.get(c, 30 if c.startswith(PREFISSO_BRI) else 10):
            # un ricambio fermo è peggio di un buco: il file della Fed di Chicago, per esempio, il 20/12 era fermo ad aprile
            errori[c] = f"ricambio fermo al {ultimo.isoformat()} ({fonti.get(c) or FONTE.get(c, 'ricambio')})"
            del dati[c]
            fonti.pop(c, None)
            continue
        fonti.setdefault(c, FONTE.get(c, "ricambio"))
    return dati, fonti, errori


def scarica_con_ricambi(codici: Iterable[str], inizio: date, http: Callable[[str], str] = ms._http,
                        oggi: date | None = None) -> tuple[dict, dict, dict]:
    """FRED prima; le serie mancanti dai ricambi. Ritorna (dati, errori, fonti): fonti ha solo le serie non FRED.
    Un errore FRED coperto dal ricambio sparisce; i gruppi di ricambio falliti si aggiungono agli errori."""
    codici = list(dict.fromkeys(codici))
    da_fred = [c for c in codici if not c.startswith(PREFISSO_BRI)]
    dati, errori = ms.scarica_fred(da_fred, inizio, http) if da_fred else ({}, {})
    mancanti = [c for c in codici if not dati.get(c)]
    fonti: dict[str, str] = {}
    chiave = os.environ.get("FRED_API_KEY", "").strip()
    if mancanti and chiave:
        da_api, err_api = scarica_fred_api([c for c in mancanti if not c.startswith(PREFISSO_BRI)], inizio, chiave, http)
        for c, s in da_api.items():
            dati[c], fonti[c] = s, "FRED (API)"
            errori.pop(c, None)
        if not da_api:
            errori.update(err_api)
        mancanti = [c for c in mancanti if not dati.get(c)]
    if mancanti:
        ricambi, fonti_r, err_r = scarica_ricambi(mancanti, inizio, http, oggi)
        fonti.update(fonti_r)
        for c, s in ricambi.items():
            dati[c] = s
            errori.pop(c, None)
        errori.update(err_r)
        for c in mancanti:
            if c.startswith(PREFISSO_BRI) and c not in dati and c not in errori:
                errori[c] = "assente nella risposta BRI"
    return dati, errori, fonti

