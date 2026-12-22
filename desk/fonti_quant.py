"""Fonti gratuite per le strategie del team quant (serie «segnale» del motore di backtest).

- `fred:<ID>`: una serie FRED (Federal Reserve di St. Louis), per esempio i tassi interbancari a 3 mesi dell'OCSE
  (IR3TIB01EZM156N per l'area euro). Ritardo di pubblicazione per frequenza, ricavata dalle date della serie:
  giornaliere 2 giorni, settimanali 7 (NFCI esce il mercoledì per la settimana chiusa il venerdì prima, STLFSI4 il
  giovedì), mensili o più lente `RITARDO_FRED_GIORNI` (prudente, niente look-ahead). `fred:<ID>@<giorni>` lo fissa a
  mano.
- `sue:<TICKER>`: la sorpresa standardizzata degli utili (SUE, Bernard e Thomas 1989) dai dati XBRL della SEC
  (companyfacts): EPS diluito del trimestre meno quello di un anno prima, diviso per la deviazione standard delle
  ultime 8 differenze. Vale dalla data di **deposito** del 10-Q o 10-K (point-in-time: il comunicato degli utili esce
  qualche giorno prima, quindi il segnale è in ritardo e prudente) per `SEDUTE_SUE` sedute, poi torna a zero.

Nessuna chiave a pagamento. La SEC vuole un User-Agent con un contatto (segreto `SEC_USER_AGENT`) e al massimo 10
richieste al secondo.
"""

from __future__ import annotations

import io
import json
import logging
import math
import os
import time
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={id}"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
SEC_FATTI = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
UA_PREDEFINITO = "desk-calcolo github.com/Sbirrondi/desk-calcolo 268245213+Sbirrondi@users.noreply.github.com"  # la SEC vuole un contatto
RITARDO_FRED_GIORNI = 45
RITARDO_PER_FREQUENZA = ((4, 2), (10, 7))  # (passo mediano massimo tra le date in giorni, ritardo in giorni)
SEDUTE_SUE = 63
INIZIO_SUE = "2009-06-01"  # i dati XBRL della SEC partono nel 2009
_CIK: dict[str, int] = {}


log = logging.getLogger(__name__)
RIPROVABILI = {403, 429, 500, 502, 503, 504}
ATTESE = (5, 20, 60)  # secondi tra i tentativi: FRED dal 19/12 risponde 403 a raffiche di richieste dalle Actions


FALLIMENTI_PER_SMETTERE = 2  # dopo 2 indirizzi falliti di fila sullo stesso sito, niente più attese
_FALLITI: dict[str, int] = {}


def con_tentativi(scarica, attese=ATTESE, dormi=time.sleep, sito: str | None = None):
    """Chiama `scarica()`; su 403/429/5xx o errore di rete aspetta e riprova, al massimo len(attese) volte in più.

    Con `sito`: se lo stesso sito ha già fallito FALLIMENTI_PER_SMETTERE volte di fila, un solo tentativo senza
    attese (un blocco fisso non si risolve aspettando, e con decine di indirizzi il giro durava più di 40 minuti).
    """
    if sito and _FALLITI.get(sito, 0) >= FALLIMENTI_PER_SMETTERE:
        attese = ()
    for attesa in (*attese, None):
        try:
            dati = scarica()
            if sito:
                _FALLITI[sito] = 0
            return dati
        except HTTPError as e:
            if e.code not in RIPROVABILI or attesa is None:
                if sito and e.code in RIPROVABILI:
                    _FALLITI[sito] = _FALLITI.get(sito, 0) + 1
                raise
        except URLError:
            if attesa is None:
                if sito:
                    _FALLITI[sito] = _FALLITI.get(sito, 0) + 1
                raise
        dormi(attesa)


def _scarica(url: str, sec: bool = False) -> bytes:  # pragma: no cover - rete, gira solo in Actions
    return con_tentativi(lambda: _scarica_una_volta(url, sec), sito=urlparse(url).netloc)


def _scarica_una_volta(url: str, sec: bool = False) -> bytes:  # pragma: no cover - rete
    ua = (os.environ.get("SEC_USER_AGENT") or UA_PREDEFINITO) if sec else UA_PREDEFINITO
    with urlopen(Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"}), timeout=30) as r:
        dati = r.read()
    if sec:
        time.sleep(0.15)
    return dati


# ---------------------------------------------------------------- FRED

def ritardo_per(date_serie: pd.DatetimeIndex) -> int:
    """Ritardo di pubblicazione dalla frequenza: passo mediano tra le date."""
    passi = pd.Series(date_serie).diff().dt.days.dropna()
    passo = float(passi.median()) if len(passi) else 31.0
    for massimo, ritardo in RITARDO_PER_FREQUENZA:
        if passo <= massimo:
            return ritardo
    return RITARDO_FRED_GIORNI


def serie_fred_da_csv(testo: str, ritardo_giorni: int | None = None, fino: date | None = None) -> pd.Series:
    """CSV di FRED (data, valore; «.» = mancante) → serie sui giorni feriali, spostata del ritardo di pubblicazione
    (None = secondo la frequenza) e portata avanti fino a `fino`."""
    df = pd.read_csv(io.StringIO(testo))
    df.columns = ["data", "valore"]
    if ritardo_giorni is None:
        ritardo_giorni = ritardo_per(pd.DatetimeIndex(pd.to_datetime(df["data"])))
    s = pd.Series(pd.to_numeric(df["valore"], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df["data"]) + pd.Timedelta(days=ritardo_giorni)).dropna()
    if s.empty:
        raise ValueError("serie FRED vuota")
    fine = pd.Timestamp(fino or date.today())
    giorni = pd.bdate_range(s.index[0], max(fine, s.index[-1]))
    return s.reindex(s.index.union(giorni)).ffill().reindex(giorni)


# Indici con la storia ricostruita all'indietro: prima della prima pubblicazione nessuno poteva usarli, e i valori
# di quegli anni sono stati stimati sapendo come è andata (il 2008 in testa). Si usano solo dalla data in cui sono
# usciti. Fonti: comunicato Chicago Fed del 5/4/2011 (NFCI online dal 13/4/2011); ALFRED, release 187 (STLFSI, primo
# valore pubblicato il 5/3/2010; la versione 4 è del 10/11/2022 e ricalcola tutto: si tiene la data della prima).
# Restano le revisioni settimanali dopo la pubblicazione: ALFRED non è raggiungibile, sono un limite dichiarato.
TEMPO_REALE_DAL = {"NFCI": "2011-04-13", "ANFCI": "2011-04-13", "NFCILEVERAGE": "2011-04-13",
                   "NFCICREDIT": "2011-04-13", "NFCIRISK": "2011-04-13", "NFCINONFINLEVERAGE": "2011-04-13",
                   "STLFSI": "2010-03-05", "STLFSI2": "2010-03-05", "STLFSI3": "2010-03-05", "STLFSI4": "2010-03-05"}


def in_tempo_reale(serie: str, s: pd.Series) -> pd.Series:
    """Taglia la storia di un indice prima della sua prima pubblicazione (TEMPO_REALE_DAL)."""
    dal = TEMPO_REALE_DAL.get(serie.partition("@")[0].upper())
    return s if dal is None else s[s.index >= pd.Timestamp(dal)]


def storico_fred(serie: str, ritardo_giorni: int | None = None) -> pd.Series:  # pragma: no cover - rete
    nome = serie
    if "@" in serie:
        serie, _, giorni = serie.partition("@")
        ritardo_giorni = int(giorni)
    return in_tempo_reale(nome, serie_fred_da_csv(_csv_fred(serie), ritardo_giorni))


# Ricambi senza FRED: DTB3 (T-bill a 3 mesi, sconto) ≈ rendimento a 3 mesi della curva del Tesoro (DGS3MO); la
# differenza è di pochi punti base, trascurabile per la liquidità remunerata dei backtest.
RICAMBI_TESORO = {"DTB3": ("daily_treasury_yield_curve", "3 mo", 1990), "DGS3MO": ("daily_treasury_yield_curve", "3 mo", 1990)}


def csv_da_tesoro(serie: str, http=None, oggi: date | None = None) -> str:
    """CSV in formato FRED (data, valore) dalla curva giornaliera del Tesoro USA, un file per anno."""
    import csv as _csv
    from datetime import datetime

    tipo, colonna, primo = RICAMBI_TESORO[serie]
    http = http or (lambda u: _scarica(u).decode("utf-8"))
    valori: dict = {}
    for anno in range(primo, (oggi or date.today()).year + 1):
        righe = _csv.reader(io.StringIO(http(TESORO_CSV.format(anno=anno, tipo=tipo)).lstrip("\ufeff")))
        teste = [h.strip().lower() for h in next(righe, [])]
        for r in righe:
            riga = dict(zip(teste, r))
            try:
                valori[datetime.strptime(riga["date"].strip()[:10], "%m/%d/%Y").date()] = float(riga[colonna])
            except (KeyError, ValueError):
                continue
    if not valori:
        raise ValueError(f"Tesoro USA: nessun dato per {serie}")
    return "observation_date," + serie + "\n" + "".join(f"{g.isoformat()},{v}\n" for g, v in sorted(valori.items()))


TESORO_CSV = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
              "{anno}/all?type={tipo}&field_tdr_date_value={anno}&page&_format=csv")
CARTELLA_FRED = Path(__file__).resolve().parents[1] / "dati" / "backtest" / "fred"


def csv_fred(serie: str, scarica=None, cartella: Path | None = None) -> str:
    """CSV di FRED con copia di riserva: quando FRED risponde si salva il testo in `dati/backtest/fred/<ID>.csv`
    (lo committano i workflow del backtest, della robustezza e dei dati); quando FRED rifiuta (403 alle Actions a
    raffiche dal 19/12) si usa l'ultima copia, dichiarandolo nel log. Senza copia l'errore resta."""
    cartella = CARTELLA_FRED if cartella is None else cartella
    file = Path(cartella) / f"{serie}.csv"
    try:
        testo = (scarica or (lambda: _scarica(FRED_CSV.format(id=serie)).decode("utf-8")))()
    except (HTTPError, URLError):
        if not file.exists():
            if serie in RICAMBI_TESORO:
                log.warning("FRED non risponde per %s: uso il Tesoro USA (%s)", serie, RICAMBI_TESORO[serie][1])
                return csv_da_tesoro(serie)
            raise
        log.warning("FRED non risponde per %s: uso la copia del %s", serie,
                    date.fromtimestamp(file.stat().st_mtime).isoformat())
        return file.read_text(encoding="utf-8")
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(testo, encoding="utf-8")
    except OSError:  # cartella non scrivibile: la copia è un di più
        pass
    return testo


@lru_cache(maxsize=None)
def _csv_fred(serie: str) -> str:  # pragma: no cover - rete; una sola richiesta per serie in ogni processo
    return csv_fred(serie)


# ---------------------------------------------------------------- SEC: utili trimestrali e SUE

def eps_trimestrali(fatti: dict) -> pd.DataFrame:
    """EPS diluito trimestrale point-in-time da companyfacts: colonne fine, depositato, eps. Il quarto trimestre si
    ricava dall'anno meno i primi tre (depositato con il 10-K)."""
    gaap = (fatti.get("facts") or {}).get("us-gaap") or {}
    righe = []
    # le aziende cambiano etichetta negli anni: si uniscono, con il diluito prima a parità di periodo
    for nome in ("EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"):
        righe += ((gaap.get(nome) or {}).get("units") or {}).get("USD/shares") or []
    trimestri, anni = {}, {}
    for r in righe:
        if r.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A") or "start" not in r or r.get("val") is None:
            continue
        inizio, fine = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
        durata = (fine - inizio).days
        chiave = fine
        depositato = pd.Timestamp(r["filed"])
        if 80 <= durata <= 100:
            if chiave not in trimestri or depositato < trimestri[chiave][0]:
                trimestri[chiave] = (depositato, float(r["val"]), inizio)
        elif 350 <= durata <= 380:
            if chiave not in anni or depositato < anni[chiave][0]:
                anni[chiave] = (depositato, float(r["val"]), inizio)
    for fine, (dep, val, inizio) in anni.items():
        if fine in trimestri:
            continue
        dentro = [v for k, v in trimestri.items() if inizio <= v[2] and k < fine]
        if len(dentro) == 3:
            trimestri[fine] = (dep, val - sum(x[1] for x in dentro), fine - pd.Timedelta(days=90))
    df = pd.DataFrame([(k, v[0], v[1]) for k, v in trimestri.items()], columns=["fine", "depositato", "eps"])
    return df.sort_values("fine").reset_index(drop=True)


def sue(eps: pd.DataFrame, minimo: int = 4) -> pd.DataFrame:
    """SUE per trimestre: (eps - eps di 4 trimestri prima) / deviazione standard delle ultime 8 differenze
    (comprese quelle passate, mai future)."""
    e = eps.copy()
    e["diff"] = e["eps"] - e["eps"].shift(4)
    sd = e["diff"].rolling(8, min_periods=minimo).std().shift(1)
    e["sue"] = e["diff"] / sd.replace(0, np.nan)
    return e.dropna(subset=["sue"])


def serie_sue(eps: pd.DataFrame, fino: date | None = None, sedute: int = SEDUTE_SUE) -> pd.Series:
    """Serie giornaliera: SUE dalla data di deposito per `sedute` sedute, poi 0; 0 prima del primo valore utile."""
    s = sue(eps)
    if s.empty:
        raise ValueError("storia degli utili troppo corta per la SUE")
    # zero (nessuna sorpresa, mai comprato) prima del primo valore: un titolo con dati corti non accorcia la storia
    # comune di tutto l'universo
    inizio = min(s["depositato"].min() - pd.Timedelta(days=1), pd.Timestamp(INIZIO_SUE))
    giorni = pd.bdate_range(inizio, pd.Timestamp(fino or date.today()))
    fuori = pd.Series(0.0, index=giorni)
    for _, r in s.sort_values("depositato").iterrows():
        dal = giorni.searchsorted(r["depositato"])
        fuori.iloc[dal:dal + sedute] = float(np.clip(r["sue"], -10, 10))
    return fuori


def cik(ticker: str) -> int:  # pragma: no cover - rete
    if not _CIK:
        dati = json.loads(_scarica(SEC_TICKERS, sec=True))
        _CIK.update({v["ticker"].upper(): int(v["cik_str"]) for v in dati.values()})
    return _CIK[ticker.upper().replace("-", ".")] if ticker.upper().replace("-", ".") in _CIK else _CIK[ticker.upper()]


AVVISI: list[str] = []  # titoli senza SUE: restano nel confronto ma non si comprano mai (dichiarato nel verdetto)


def storico_sue(ticker: str) -> pd.Series:  # pragma: no cover - rete
    try:
        fatti = json.loads(_scarica(SEC_FATTI.format(cik=cik(ticker)), sec=True))
        return serie_sue(eps_trimestrali(fatti))
    except Exception as e:
        AVVISI.append(f"{ticker}: SUE non disponibile ({type(e).__name__}), mai comprato")
        return pd.Series(0.0, index=pd.bdate_range("2009-01-01", pd.Timestamp(date.today())))


# ---------------------------------------------------------------- CBOE put/call e AAII

CBOE_INDICI = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{nome}_History.csv"
CBOE_PC = "https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/{nome}.csv"
AAII = "https://www.aaii.com/files/surveys/sentiment.xls"


def serie_cboe_da_csv(testo: str) -> pd.Series:
    """Archivio CBOE dei rapporti put/call (righe di avvertenze, poi DATE,...,P/C Ratio) → serie del rapporto,
    utilizzabile dal giorno lavorativo dopo. L'archivio gratuito si ferma a ottobre 2019 (dichiarato)."""
    righe = testo.splitlines()
    inizio = next(i for i, r in enumerate(righe) if r.upper().startswith("DATE") or r.upper().startswith("TRADE_DATE"))
    df = pd.read_csv(io.StringIO("\n".join(righe[inizio:])))
    col = next(c for c in df.columns if "P/C" in c.upper() or "RATIO" in c.upper())
    s = pd.Series(pd.to_numeric(df[col], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df[df.columns[0]], errors="coerce")).dropna()
    s = s[s.index.notna()].sort_index()
    s = s[~s.index.duplicated(keep="last")]
    s.index = s.index + pd.offsets.BDay(1)
    return s


def serie_indice_cboe(testo: str) -> pd.Series:
    """Storico di un indice CBOE (BXM, CLL, PUT, PPUT...): CSV con la data in prima colonna e la chiusura in CLOSE (o
    nell'ultima colonna). Valore di fine giornata, come un prezzo: nessun ritardo."""
    df = pd.read_csv(io.StringIO(testo))
    col = next((c for c in df.columns if c.strip().upper() == "CLOSE"), df.columns[-1])
    s = pd.Series(pd.to_numeric(df[col], errors="coerce").to_numpy(),
                  index=pd.to_datetime(df[df.columns[0]], errors="coerce")).dropna()
    s = s[s.index.notna() & (s > 0)].sort_index()
    return s[~s.index.duplicated(keep="last")]


def serie_aaii(df: pd.DataFrame, misura: str = "spread") -> pd.Series:
    """Foglio AAII (data, rialzisti, neutrali, ribassisti in frazioni) → `spread` (rialzisti meno ribassisti),
    `rialzisti` o `ribassisti`; il sondaggio chiude il mercoledì ed esce il giovedì: si usa dal giorno lavorativo
    dopo la data, portato avanti al massimo 10 giorni."""
    righe = []
    for r in df.itertuples(index=False):
        d = pd.to_datetime(r[0], errors="coerce")
        valori = [pd.to_numeric(x, errors="coerce") for x in r[1:4]]
        if pd.notna(d) and all(pd.notna(v) for v in valori):
            righe.append((d, *valori))
    t = pd.DataFrame(righe, columns=["data", "rialzisti", "neutrali", "ribassisti"]).set_index("data").sort_index()
    t = t[~t.index.duplicated(keep="last")]
    s = {"spread": t["rialzisti"] - t["ribassisti"], "rialzisti": t["rialzisti"],
         "ribassisti": t["ribassisti"]}[misura]
    s.index = s.index + pd.offsets.BDay(1)
    giorni = pd.bdate_range(s.index[0], s.index[-1] + pd.offsets.BDay(5))
    return s.reindex(s.index.union(giorni)).ffill(limit=10).reindex(giorni)


SEDUTE_EAR = 63


def serie_ear(prezzi: pd.Series, annunci: list[tuple[pd.Timestamp, str]], finestra: int = 8,
              sedute: int = SEDUTE_EAR) -> pd.Series:
    """Mossa reale contro mossa tipica sui conti (proxy storico gratuito della «mossa attesa» delle opzioni, che non
    ha uno storico gratis): per ogni annuncio (giorno, momento `prima`|`dopo`|`?`) la reazione del prezzo, dalla
    chiusura prima dell'annuncio alla seduta di reazione (due sedute se il momento non si sa), divisa per la deviazione
    delle ultime `finestra` reazioni. Vale dalla seduta di reazione per `sedute` sedute, poi 0 (come la SUE)."""
    c = prezzi.dropna().astype(float)
    idx = c.index
    reazioni = []
    for giorno, momento in sorted(annunci):
        g = pd.Timestamp(giorno).normalize()
        i = idx.searchsorted(g)  # prima seduta >= giorno
        if i >= len(idx) or i == 0:
            continue
        if momento == "prima":
            a, b = i - 1, i
        elif momento == "dopo":
            a, b = (i, i + 1) if idx[i] == g else (i - 1, i)
        else:
            a, b = i - 1, min(i + 1, len(idx) - 1)
        if b >= len(idx):
            continue
        reazioni.append((idx[b], float(c.iloc[b] / c.iloc[a] - 1)))
    fuori = pd.Series(0.0, index=pd.bdate_range(min(idx[0], pd.Timestamp(INIZIO_SUE)), idx[-1]))
    storia = []
    for d, r in reazioni:
        if len(storia) >= 4:
            tipica = float(np.std(storia[-finestra:], ddof=1)) or float("nan")
            z = r / tipica if math.isfinite(tipica) and tipica > 0 else 0.0
            dal = fuori.index.searchsorted(d)
            fuori.iloc[dal:dal + sedute] = float(np.clip(z, -10, 10))
        storia.append(r)
    return fuori


def storico_ear(ticker: str) -> pd.Series:  # pragma: no cover - rete, gira solo in Actions
    import yfinance as yf

    from .backtest import storico_yahoo

    try:
        date_annunci = yf.Ticker(ticker).get_earnings_dates(limit=100)
        annunci = []
        for ts in date_annunci.index:
            t = pd.Timestamp(ts)
            ora = t.hour + t.minute / 60
            momento = "prima" if 0 < ora < 9.5 else "dopo" if ora >= 16 else "?"
            annunci.append((t.tz_localize(None).normalize() if t.tzinfo else t.normalize(), momento))
        return serie_ear(storico_yahoo(ticker), annunci)
    except Exception as e:
        AVVISI.append(f"{ticker}: reazioni agli utili non disponibili ({type(e).__name__}), mai comprato")
        return pd.Series(0.0, index=pd.bdate_range(INIZIO_SUE, pd.Timestamp(date.today())))


def storico_insider(ticker: str, solo_opportunisti: bool = False) -> pd.Series:  # pragma: no cover - archivio
    from .config import carica_config
    from .storici_insider import leggi, opportunisti, serie_insider

    df, fine = leggi(carica_config().cartella_dati / "storici")
    return serie_insider(opportunisti(df) if solo_opportunisti else df, fine, ticker)


RIUNIONI = "riunioni_banche_centrali.csv"


def serie_riunioni(testo: str, banca: str, fino: pd.Timestamp | None = None) -> pd.Series:
    """Giorni di decisione di una banca centrale (FOMC, BCE) dal CSV data,banca → 1 nel giorno dell'annuncio, 0 negli
    altri giorni feriali. Sono riunioni programmate, note con mesi di anticipo: usarle non è look-ahead."""
    df = pd.read_csv(io.StringIO(testo), parse_dates=["data"])
    date_b = pd.DatetimeIndex(df.loc[df["banca"] == banca, "data"])
    if date_b.empty:
        raise ValueError(f"riunioni: banca sconosciuta {banca}")
    fine = max(date_b.max(), fino or pd.Timestamp(date.today()))
    giorni = pd.bdate_range("2000-01-03", fine)
    return pd.Series(giorni.isin(date_b).astype(float), index=giorni)


def storico_riunioni(banca: str) -> pd.Series:  # pragma: no cover - legge il file su disco
    from .config import carica_config

    testo = (carica_config().cartella_dati / "storici" / RIUNIONI).read_text(encoding="utf-8")
    return serie_riunioni(testo, banca)


def storico_segnale(simbolo: str) -> pd.Series:  # pragma: no cover - rete
    """Serie per i simboli con prefisso: fred:<ID>, sue:<TICKER>, cboe:<equitypc|totalpc|indexpc>,
    cboeidx:<BXM|CLL|PUT|...> (indici CBOE), aaii:<spread|rialzisti|ribassisti>, insider:<TICKER|MERCATO>,
    insideropp:<TICKER|MERCATO> (solo acquisti opportunistici), riunioni:<FOMC|BCE>, cot:<CODICE CFTC> (pressione di copertura), finra:<SIMBOLO> (quota short), ampiezza:<PANIERE>, yahoo:<SIMBOLO> (prezzo usato solo come segnale)."""
    fonte, _, nome = simbolo.partition(":")
    if fonte == "fred":
        return storico_fred(nome)
    if fonte == "sue":
        return storico_sue(nome)
    if fonte == "ear":
        return storico_ear(nome)
    if fonte == "cboeidx":
        return serie_indice_cboe(_scarica(CBOE_INDICI.format(nome=nome)).decode("utf-8", "replace"))
    if fonte == "cboe":
        return serie_cboe_da_csv(_scarica(CBOE_PC.format(nome=nome)).decode("utf-8", "replace"))
    if fonte == "aaii":
        return serie_aaii(pd.read_excel(io.BytesIO(_scarica(AAII)), header=None), nome)
    if fonte == "insider":
        return storico_insider(nome)
    if fonte == "riunioni":
        return storico_riunioni(nome)
    if fonte == "insideropp":
        return storico_insider(nome, solo_opportunisti=True)
    if fonte == "finra":  # quota di volume short FINRA (archivio del repo pubblico), dalla seduta dopo
        from .volume_short import storico_finra

        return storico_finra(nome)
    if fonte == "cot":  # pressione di copertura dei commerciali CFTC, dal lunedì dopo la pubblicazione
        from .cot_storico import storico_pressione

        return storico_pressione(nome)
    if fonte == "ampiezza":  # quota dei titoli di un paniere sopra la media a 200 sedute (B-178)
        from .ampiezza_storica import storico_ampiezza

        return storico_ampiezza(nome)
    if fonte == "yahoo":  # un prezzo Yahoo usato solo come segnale (es. yahoo:HG=F), non negoziato
        from . import backtest as bt

        return bt.storico_yahoo(nome)
    raise ValueError(f"Fonte sconosciuta: {fonte}")


def _finito(x) -> bool:
    return x is not None and math.isfinite(float(x))
