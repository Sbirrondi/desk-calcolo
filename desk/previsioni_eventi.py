"""Previsioni a scadenza breve sui dati e sulle decisioni macro (23/12/2026).

Registro: `config/previsioni_eventi.yaml`, scritto PRIMA di ogni evento. Una previsione dice: quale serie FRED,
quale osservazione (il mese, il trimestre o il giorno), quale misura (livello, variazione, variazione %), il
confronto con una soglia, e tre probabilità: del desk, del caso (frequenza della stessa condizione negli ultimi 24
periodi, calcolata qui con `base`) e del mercato quando si ricava da fonti gratuite (consenso, futures). `motivo`
dice perché è scritta: `scostamento` (il desk ha un motivo per allontanarsi dal mercato) o `calibrazione`.

Giudizio con la **prima uscita**: ALFRED dice in che giorno è uscita la prima volta l'osservazione
(`output_type=4`); si legge la serie com'era quel giorno (così il mese prima è quello rivisto nello stesso
comunicato, come per gli occupati) e si arrotonda come la pubblica l'ufficio statistico. Se la prima uscita è
precedente al giorno in cui la previsione è stata scritta, la previsione non vale. Le previsioni con lo stesso
`evento` contano come un solo caso nella pagella delle letture macro.

Gira solo dalle Actions del repo pubblico (FRED_API_KEY nei segreti, mai nei file né nei messaggi d'errore):
`python -m desk.previsioni_eventi base|giudica`. Il calcolo è separato dalla rete e si prova con dati finti.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import yaml

REGISTRO = Path("config/previsioni_eventi.yaml")
CARTELLA = Path("dati/previsioni_eventi")
MISURE = ("livello", "variazione", "variazione_pct")
CONFRONTI = {">=": lambda a, b: a >= b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, "<": lambda a, b: a < b}
MOTIVI = ("scostamento", "calibrazione")
FRED = ("https://api.stlouisfed.org/fred/series/observations?series_id={s}&file_type=json&api_key={k}"
        "&observation_start={inizio}")
VINTAGE = FRED + "&realtime_start={g}&realtime_end={g}"
PRIMA = FRED + "&realtime_start=1776-07-04&realtime_end=9999-12-31&output_type=4"


def valida(p: dict) -> dict:
    for k in ("id", "evento", "data_evento", "serie", "osservazione", "misura", "confronto", "soglia", "p_desk",
              "motivo", "scritta", "perche"):
        if p.get(k) in (None, ""):
            raise ValueError(f"{p.get('id') or '?'}: manca «{k}»")
    if p["misura"] not in MISURE or p["confronto"] not in CONFRONTI or p["motivo"] not in MOTIVI:
        raise ValueError(f"{p['id']}: misura, confronto o motivo non ammessi")
    if p["misura"] != "livello" and not p.get("precedente"):
        raise ValueError(f"{p['id']}: una variazione vuole «precedente»")
    if not isinstance(p["data_evento"], date) or not isinstance(p["scritta"], date) or p["scritta"] >= p["data_evento"]:
        raise ValueError(f"{p['id']}: la previsione va scritta prima dell'evento")
    for k in ("p_desk", "p_caso", "p_mercato"):
        if p.get(k) is not None and not 0 < float(p[k]) < 1:
            raise ValueError(f"{p['id']}: {k} fuori da (0, 1)")
    return p


def carica(percorso: Path = REGISTRO) -> list[dict]:
    d = yaml.safe_load(Path(percorso).read_text(encoding="utf-8")) or {}
    out = [valida(p) for p in d.get("previsioni") or []]
    if len({p["id"] for p in out}) != len(out):
        raise ValueError("id doppi nel registro delle previsioni")
    return out


def misura(p: dict, valori: dict[str, float]) -> float | None:
    """Il numero da confrontare con la soglia, arrotondato a `decimali` come lo pubblica l'ufficio."""
    oss = valori.get(str(p["osservazione"]))
    if oss is None:
        return None
    if p["misura"] == "livello":
        x = oss
    else:
        prec = valori.get(str(p["precedente"]))
        if prec is None:
            return None
        x = oss - prec if p["misura"] == "variazione" else (oss / prec - 1) * 100
    return round(x, int(p.get("decimali", 1)))


def esito(p: dict, valori: dict[str, float]) -> dict | None:
    x = misura(p, valori)
    if x is None:
        return None
    return {"valore": x, "esito": int(CONFRONTI[p["confronto"]](x, float(p["soglia"])))}


def frequenza(p: dict, storia: dict[str, float], periodi: int = 24) -> float | None:
    """p del caso: quante volte la stessa condizione è stata vera negli ultimi `periodi` periodi della serie."""
    giorni = sorted(storia)
    casi = []
    for i in range(1, len(giorni)):
        prova = dict(p, osservazione=giorni[i], precedente=giorni[i - 1])
        e = esito(prova, storia)
        if e:
            casi.append(e["esito"])
    casi = casi[-periodi:]
    return round(sum(casi) / len(casi), 2) if len(casi) >= 12 else None


# ---------------------------------------------------------------- rete (solo Actions)

def _http(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(type(e).__name__) from None


def _valori(testo: str) -> dict[str, float]:
    return {o["date"]: float(o["value"]) for o in json.loads(testo).get("observations", [])
            if o.get("value") not in (None, ".", "")}


def giudica(previsioni: list[dict], chiave: str, oggi: date, http: Callable[[str], str] = _http,
            prima: dict | None = None) -> dict:
    fatti = {e["id"]: e for e in (prima or {}).get("esiti") or []}
    out, errori = [], {}
    for p in previsioni:
        if p["id"] in fatti:
            out.append(fatti[p["id"]])
            continue
        if oggi <= p["data_evento"]:
            continue
        inizio = (date.fromisoformat(str(p.get("precedente") or p["osservazione"])) - timedelta(days=40)).isoformat()
        try:
            uscite = {o["date"]: o.get("realtime_start") for o in
                      json.loads(http(PRIMA.format(s=p["serie"], k=chiave, inizio=inizio))).get("observations", [])
                      if o.get("value") not in (None, ".", "")}
            giorno = uscite.get(str(p["osservazione"]))
            if not giorno:
                errori[p["id"]] = "dato non ancora uscito"
                continue
            if date.fromisoformat(giorno) <= p["scritta"]:
                errori[p["id"]] = "uscito prima della previsione: non vale"
                continue
            v = _valori(http(VINTAGE.format(s=p["serie"], k=chiave, inizio=inizio, g=giorno)))
        except (RuntimeError, ValueError, KeyError) as e:
            errori[p["id"]] = str(e) if isinstance(e, RuntimeError) else type(e).__name__
            continue
        e = esito(p, v)
        if e is None:
            errori[p["id"]] = "dato non ancora uscito"
            continue
        out.append({"id": p["id"], "evento": p["evento"], "data_evento": p["data_evento"].isoformat(),
                    "letto_il": giorno, **e, "p_desk": p["p_desk"], "p_caso": p.get("p_caso"),
                    "p_mercato": p.get("p_mercato"), "motivo": p["motivo"]})
    return {"creato": datetime.now(timezone.utc).isoformat(timespec="seconds"), "esiti": out, "errori": errori}


def base(previsioni: list[dict], chiave: str, http: Callable[[str], str] = _http) -> dict:
    """Ultimi valori e p del caso per ogni previsione: serve a scrivere le soglie, prima dell'evento."""
    out = {}
    for p in previsioni:
        try:
            v = _valori(http(FRED.format(s=p["serie"], k=chiave, inizio="2019-01-01")))
        except RuntimeError as e:
            out[p["id"]] = {"errore": str(e)}
            continue
        ultimi = sorted(v)[-4:]
        out[p["id"]] = {"ultimi": {g: v[g] for g in ultimi}, "p_caso": frequenza(p, v)}
    return out


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = sys.argv[1:] if argv is None else argv
    chiave = os.environ.get("FRED_API_KEY", "").strip()
    if not chiave:
        print("FRED_API_KEY mancante")
        return 1
    CARTELLA.mkdir(parents=True, exist_ok=True)
    previsioni = carica()
    if argv and argv[0] == "base":
        b = base(previsioni, chiave)
        (CARTELLA / "base.json").write_text(json.dumps(b, ensure_ascii=False, indent=1))
        print(json.dumps(b, ensure_ascii=False, indent=1))
        return 0
    f = CARTELLA / "esiti.json"
    prima = json.loads(f.read_text()) if f.exists() else None
    g = giudica(previsioni, chiave, datetime.now(timezone.utc).date(), prima=prima)
    f.write_text(json.dumps(g, ensure_ascii=False, indent=1))
    print("esiti:", len(g["esiti"]), "errori:", g["errori"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
