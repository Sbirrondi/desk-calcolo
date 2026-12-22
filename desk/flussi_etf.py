"""B-174. Flussi degli ETF: quote create e rimborsate ogni giorno, dai file pubblici di State Street (SPDR).

Quando entra denaro in un ETF il gestore crea quote nuove, quando esce le rimborsa: la variazione delle quote in
circolazione è il flusso vero, non il volume scambiato. State Street pubblica per ogni fondo la storia completa di
valore, quote e patrimonio in un file (`navhist`); gli altri emittenti no (iShares ha tolto i file, Invesco non li ha), quindi
ogni mercato è letto con il suo fondo SPDR: JNK al posto di HYG, SPTL di TLT, SPSM di IWM, SPEM di EEM, XLK di QQQ.

- flusso di un giorno = variazione % delle quote, corretta per i frazionamenti (quote e valore saltano al contrario);
- misura = somma su 5 sedute contro la sua storia delle 252 finestre precedenti (z);
- `dopo_estremi` = resa media del valore della quota nelle 20 sedute dopo un estremo, contro la media di sempre: dice se il
  segnale ha contato in passato. Parte dalla seduta dopo il dato (il file esce la mattina seguente), dividendi esclusi.

Gira nel motore del mattino pubblico: archivio in `dati/flussi_etf/storico/<TICKER>.csv` per un backtest futuro.
"""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

URL = "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/navhist-us-en-{t}.xlsx"
ETF = {"SPY": "azioni USA", "XLK": "tecnologia USA", "XLF": "finanza USA", "XLE": "energia USA",
       "SPSM": "small cap USA", "SPDW": "sviluppati fuori USA", "SPEM": "emergenti", "GLD": "oro",
       "SPTL": "Treasury lunghi", "JNK": "high yield", "BIL": "T-bill (parcheggio)"}
FINESTRA, STORIA, SOGLIA, DOPO = 5, 252, 2.0, 20
RIGHE_BRIEF = 2  # i più lontani dal solito
GIORNI_FERMO = 6  # oltre, il file dell'emittente è indietro: niente riga nel brief
CARTELLA = Path("flussi_etf")
NOTA = ("Quote create o rimborsate, fonte State Street. Le settimane di scadenza trimestrale e di fine anno gonfiano i flussi "
        "di SPY per ragioni tecniche.")


def _num(x) -> float | None:
    try:
        v = float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def leggi_spdr(contenuto: bytes) -> pd.DataFrame:
    """File `navhist` → tabella per data con `nav` e `quote`; righe senza quote o a zero (avvio del fondo) saltate."""
    from openpyxl import load_workbook

    righe = {}
    for r in load_workbook(io.BytesIO(contenuto), read_only=True).active.iter_rows(values_only=True):
        try:
            g = r[0] if isinstance(r[0], datetime) else datetime.strptime(str(r[0]), "%d-%b-%Y")
        except (ValueError, IndexError):
            continue
        nav, quote = (_num(r[1]), _num(r[2])) if len(r) > 2 else (None, None)
        if nav and quote:
            righe[pd.Timestamp(g)] = {"nav": nav, "quote": quote}
    if not righe:
        raise ValueError("nessuna riga con data, valore e quote")
    return pd.DataFrame.from_dict(righe, orient="index").sort_index()


def pulisci(df: pd.DataFrame) -> pd.DataFrame:
    """Toglie i giorni isolati con le quote lontane oltre il 5% sia dal giorno prima sia da quello dopo, che tra loro
    coincidono entro l'1%: righe sbagliate del file (7/10/2014 su quasi tutti i fondi) o quote create e rimborsate subito,
    che non sono un flusso. L'archivio resta com'è uscito e l'ultimo giorno resta, perché non si può giudicare. Guarda il
    giorno dopo: un backtest non deve usarla così."""
    q, prima, poi = df["quote"], df["quote"].shift(1), df["quote"].shift(-1)
    return df[~(((q / prima - 1).abs() > 0.05) & ((q / poi - 1).abs() > 0.05) & ((poi / prima - 1).abs() < 0.01))]


def flussi(df: pd.DataFrame) -> pd.Series:
    """Variazione % giornaliera delle quote. Un frazionamento (quote e valore che saltano in verso opposto, con patrimonio
    quasi fermo) non è un flusso: si toglie il fattore."""
    rq, rn = df["quote"] / df["quote"].shift(1), df["nav"] / df["nav"].shift(1)
    split = ((rn < 0.7) | (rn > 1.45)) & ((rq * rn - 1).abs() < 0.2)
    return 100 * (rq.where(~split, rq * rn) - 1)


def rendimenti(df: pd.DataFrame) -> pd.Series:
    rq, rn = df["quote"] / df["quote"].shift(1), df["nav"] / df["nav"].shift(1)
    split = ((rn < 0.7) | (rn > 1.45)) & ((rq * rn - 1).abs() < 0.2)
    return (rn.where(~split, 1.0) - 1).fillna(0.0)


def misura(df: pd.DataFrame) -> pd.DataFrame:
    f = flussi(df).rolling(FINESTRA).sum()
    prima = f.shift(1).rolling(STORIA, min_periods=STORIA // 2)
    return pd.DataFrame({"flusso_5g_pct": f, "z": (f - prima.mean()) / prima.std().replace(0, np.nan)})


def dopo_estremi(df: pd.DataFrame, z: pd.Series, soglia: float = SOGLIA) -> dict:
    """Resa % nelle `DOPO` sedute dopo un estremo, dalla seduta seguente. Gli estremi entro `DOPO` sedute dal precedente
    dello stesso segno sono lo stesso episodio."""
    livello = (1 + rendimenti(df)).cumprod()
    resa = 100 * (livello.shift(-1 - DOPO) / livello.shift(-1) - 1)
    out = {"media_sempre": round(float(resa.mean()), 2) if resa.notna().any() else None}
    for nome, vero in (("entrate", z > soglia), ("uscite", z < -soglia)):
        episodi, ultimo = [], -DOPO - 1
        for i in np.flatnonzero(vero.to_numpy()):
            if i - ultimo > DOPO:
                ultimo = i
                if pd.notna(resa.iloc[i]):
                    episodi.append(float(resa.iloc[i]))
        out[nome] = {"casi": len(episodi), "media": round(float(np.mean(episodi)), 2) if episodi else None}
    return out


def valuta(tabelle: dict[str, pd.DataFrame], oggi: date, errori: dict | None = None) -> dict:
    fondi, brief = {}, []
    for t, df in tabelle.items():
        df = pulisci(df[df.index <= pd.Timestamp(oggi)])
        if len(df) <= FINESTRA:
            continue
        m = misura(df)
        ultimo, z = df.index[-1], m["z"].iloc[-1]
        ieri = m["z"].iloc[-2]
        z = round(float(z), 2) if pd.notna(z) else None
        f5 = float(m["flusso_5g_pct"].iloc[-1])
        patrimonio = float(df["nav"].iloc[-1] * df["quote"].iloc[-1]) / 1e9
        fermo = (oggi - ultimo.date()).days > GIORNI_FERMO
        giudizio = "storia corta" if z is None else "entrate forti" if z > SOGLIA else "uscite forti" if z < -SOGLIA \
            else "normale"
        fondi[t] = {"mercato": ETF.get(t, t), "data": ultimo.date().isoformat(),
                    "flusso_1g_pct": round(float(flussi(df).iloc[-1]), 2), "flusso_5g_pct": round(f5, 2),
                    "flusso_5g_mld": round(patrimonio * (1 - 1 / (1 + f5 / 100)), 2), "z": z, "giudizio": giudizio,
                    "patrimonio_mld": round(patrimonio, 1), "indietro": fermo, "sedute": len(df),
                    "dopo_estremi": dopo_estremi(df, m["z"])}
        nuovo = z is not None and abs(z) > SOGLIA and not (pd.notna(ieri) and abs(ieri) > SOGLIA and ieri * z > 0)
        if nuovo and not fermo:
            d = fondi[t]["dopo_estremi"]["entrate" if z > 0 else "uscite"]
            brief.append((-abs(z), f"ETF {ETF.get(t, t)} ({t}): {giudizio} in 5 sedute, {_pz(f5, '+.1f')}% delle quote "
                         f"({_pz(fondi[t]['flusso_5g_mld'], '+.1f')} mld $, z {_pz(z, '+.1f')}, dati al {ultimo:%d/%m}). "
                         + (f"In passato, dopo {d['casi']} casi simili: {_pz(d['media'], '+.1f')}% in {DOPO} sedute "
                            f"contro {_pz(fondi[t]['dopo_estremi']['media_sempre'], '+.1f')}% di media." if d["casi"] >= 10 else
                            "Troppo pochi casi simili per dire cosa succede dopo.")))
    return {"data": oggi.isoformat(), "fonte": "State Street, file navhist", "nota": NOTA, "fondi": fondi,
            "per_il_brief": [r for _, r in sorted(brief)[:RIGHE_BRIEF]], "errori": errori or {}}


def _pz(x, forma: str) -> str:
    """Numero per i testi del PM: decimali con la virgola (prova generale del brief, 22/12)."""
    return "n.d." if x is None else format(x, forma).replace(".", ",")


def in_markdown(q: dict) -> str:
    r = [f"# Flussi degli ETF · {q['data']}", "", q["nota"], "",
         "| Mercato | ETF | Dati al | Flusso 5 sedute | Miliardi $ | z | Giudizio | Dopo le entrate forti (casi) | "
         "Dopo le uscite forti (casi) | Media di sempre |", "|---|---|---|---:|---:|---:|---|---:|---:|---:|"]
    for t, v in q["fondi"].items():
        d = v["dopo_estremi"]
        r.append(f"| {v['mercato']} | {t} | {v['data']}{' (indietro)' if v['indietro'] else ''} | {_pz(v['flusso_5g_pct'], '+.2f')}% | "
                 f"{_pz(v['flusso_5g_mld'], '+.2f')} | {_pz(v['z'], '+.1f')} | {v['giudizio']} | "
                 f"{_pz(d['entrate']['media'], '+.1f')}% ({d['entrate']['casi']}) | "
                 f"{_pz(d['uscite']['media'], '+.1f')}% ({d['uscite']['casi']}) | {_pz(d['media_sempre'], '+.1f')}% |")
    r += ["", f"Le ultime tre colonne sono la resa della quota nelle {DOPO} sedute dopo, dividendi esclusi."]
    if q["errori"]:
        r += ["", "Fondi non letti oggi: " + "; ".join(f"{k} ({v})" for k, v in q["errori"].items())]
    r += ["", "## Per il brief", *(f"- {x}" for x in q["per_il_brief"] or ["Nessun flusso nuovo fuori dal solito."])]
    return "\n".join(r) + "\n"


def leggi_archivio(f: Path) -> pd.DataFrame | None:
    if not f.is_file():
        return None
    return pd.read_csv(f, index_col="data", parse_dates=["data"])[["nav", "quote"]]


def unisci(vecchio: pd.DataFrame | None, nuovo: pd.DataFrame) -> pd.DataFrame:
    """Il file dell'emittente vince (corregge i giorni passati); l'archivio conserva ciò che il file non ha più."""
    return nuovo if vecchio is None else nuovo.combine_first(vecchio).sort_index()


def _http(url: str) -> bytes:  # pragma: no cover - rete
    from urllib.request import Request, urlopen
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) desk-calcolo"}), timeout=60) as r:
        return r.read(20_000_000)


def raccogli(config, http: Callable[[str], bytes] | None = None, oggi: date | None = None,
             elenco: list[str] | None = None) -> dict:
    oggi, http = oggi or date.today(), http or _http
    cartella = config.cartella_dati / CARTELLA
    (cartella / "storico").mkdir(parents=True, exist_ok=True)
    tabelle, errori = {}, {}
    for t in elenco or ETF:
        f = cartella / "storico" / f"{t}.csv"
        archivio = leggi_archivio(f)
        try:
            archivio = unisci(archivio, leggi_spdr(http(URL.format(t=t.lower()))))
            with f.open("w", encoding="utf-8", newline="") as h:
                w = csv.writer(h, lineterminator="\n")
                w.writerow(["data", "nav", "quote"])
                w.writerows([i.date().isoformat(), f"{r.nav:.6f}", f"{r.quote:.0f}"] for i, r in archivio.iterrows())
        except Exception as e:  # noqa: BLE001 - un fondo che manca non ferma gli altri
            errori[t] = f"{type(e).__name__}: {e}"[:200]
        if archivio is not None:
            tabelle[t] = archivio
    if len(errori) == len(elenco or ETF):
        raise ValueError(f"flussi ETF: nessun file letto ({next(iter(errori.values()))})")
    q = valuta(tabelle, oggi, errori)
    testo = json.dumps(q, ensure_ascii=False, indent=1)
    (cartella / "ultimo.json").write_text(testo, encoding="utf-8")
    (cartella / f"{q['data']}.json").write_text(testo, encoding="utf-8")
    (cartella / "ultimo.md").write_text(in_markdown(q), encoding="utf-8")
    return q
