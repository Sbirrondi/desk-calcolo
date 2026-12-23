"""Valutazione del book dichiarato con le sole quotazioni del pacchetto."""

from __future__ import annotations

import json
import math
from datetime import date

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .config import Config
from .dati import Quotazione

ETA_MASSIMA_GIORNI = 4  # comprende il fine settimana e un giorno festivo


class _Lettore(yaml.SafeLoader):
    """Evita che una seconda chiave, ad esempio posizioni, cancelli la prima."""

    def construct_mapping(self, node, deep=False):
        dati = super().construct_mapping(node, deep=deep)
        if len(dati) != len(node.value):
            raise ValueError(f"Chiave duplicata in posizioni.yaml nel blocco alla riga {node.start_mark.line + 1}")
        return dati


class Posizione(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    ticker: str = Field(pattern=r"^[A-Z0-9.^=-]+$")
    quantita: float = Field(strict=True)
    prezzo_medio_carico: float | None = Field(default=None, gt=0, strict=True)
    valuta: str = Field(pattern=r"^[A-Z]{3}$")
    gruppo: str = Field(min_length=1)
    asset_class: str = Field(min_length=1)
    # Certificati a leva (es. leva fissa 5x, short 6x): il prezzo si stima dal sottostante.
    sottostante: str | None = Field(default=None, pattern=r"^[A-Z0-9.^=-]+$")
    leva: float | None = Field(default=None, strict=True)  # con segno: +5 lungo, -6 corto
    prezzo_sottostante_carico: float | None = Field(default=None, gt=0, strict=True)
    data_carico: date | None = None  # giorno dell'acquisto: abilita la stima con leva ricalcolata ogni giorno
    estinto: date | None = None  # certificato estinto (barriera toccata): vale 0, perdita = tutto il costo

    @field_validator("sottostante", mode="before")
    @classmethod
    def _sottostante_maiuscolo(cls, v):
        return v.strip().upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _certificato_coerente(self):
        if (self.sottostante is None) != (self.leva is None):
            raise ValueError("Per un certificato a leva servono sia sottostante sia leva")
        if self.leva is not None and (self.leva == 0 or not math.isfinite(self.leva)):
            raise ValueError("Leva nulla o non valida")
        if (self.prezzo_sottostante_carico is not None or self.data_carico is not None
                or self.estinto is not None) and self.sottostante is None:
            raise ValueError("prezzo_sottostante_carico, data_carico ed estinto valgono solo per i certificati")
        return self

    @property
    def simbolo_prezzo(self) -> str:
        """Il simbolo da quotare: il sottostante per i certificati, altrimenti il titolo."""
        return self.sottostante or self.ticker

    @field_validator("ticker", mode="before")
    @classmethod
    def _maiuscolo(cls, v):
        return v.strip().upper() if isinstance(v, str) else v

    @field_validator("valuta", mode="before")
    @classmethod
    def _valuta(cls, v):
        if not isinstance(v, str):
            return v
        v = v.strip()
        if v in ("GBp", "ZAc") or v.upper() in ("GBX", "ILA"):
            raise ValueError("Le quotazioni in sottounità monetarie non sono supportate")
        return v.upper()

    @field_validator("quantita")
    @classmethod
    def _non_zero(cls, v):
        if v == 0:
            raise ValueError("Quantità nulla, rimuovi la posizione")
        return v


class _Book(BaseModel):
    model_config = ConfigDict(extra="forbid")
    posizioni: list[Posizione]


def carica(config: Config) -> list[Posizione]:
    percorso = config.radice / "portafoglio" / "posizioni.yaml"
    if not percorso.is_file():
        return []
    try:
        dati = yaml.load(percorso.read_text(encoding="utf-8"), Loader=_Lettore)
        posizioni = _Book.model_validate(dati).posizioni
    except yaml.YAMLError as exc:
        punto = getattr(exc, "problem_mark", None)
        riga = f" alla riga {punto.line + 1}" if punto else ""
        raise ValueError(f"Sintassi non valida in posizioni.yaml{riga}") from exc
    except ValidationError as exc:
        errore = exc.errors(include_input=False)[0]
        loc = errore["loc"]
        dove = f"posizione {loc[1] + 1}" if len(loc) > 1 and isinstance(loc[1], int) else "posizioni"
        if len(loc) > 2 and loc[2] in Posizione.model_fields:
            dove += f", campo {loc[2]}"
        motivo = errore.get("ctx", {}).get("error") or {
            "missing": "Campo obbligatorio mancante",
            "extra_forbidden": "Campo non previsto",
        }.get(errore["type"], "Valore non valido")
        raise ValueError(f"{motivo} in posizioni.yaml ({dove})") from exc
    if len({p.ticker for p in posizioni}) != len(posizioni):
        raise ValueError("Ticker duplicato nel book, aggrega le quantità per strumento")
    return posizioni


def base(config: Config) -> str:
    return config.dati.get("desk", {}).get("valuta_base", "EUR").strip().upper()


def simboli(posizioni: list[Posizione], valuta_base: str) -> list[str]:
    """Richiede i cambi in unità di valuta estera per una unità della base."""
    titoli = list(dict.fromkeys(p.simbolo_prezzo for p in posizioni))
    cambi = [f"{valuta_base}{p.valuta}=X" for p in posizioni if p.valuta != valuta_base]
    return titoli + cambi


def _prezzo(quotazioni: dict[str, Quotazione], ticker: str, oggi: date) -> Quotazione | None:
    q = quotazioni.get(ticker)
    if not q or q.ticker != ticker or q.errore or type(q.prezzo) not in (int, float):
        return None
    if not math.isfinite(q.prezzo) or q.prezzo <= 0:
        return None
    try:
        eta = (oggi - date.fromisoformat(q.data)).days
    except (TypeError, ValueError):
        return None
    return q if 0 <= eta <= ETA_MASSIMA_GIORNI else None


def _riga(p: Posizione, quotazioni: dict[str, Quotazione], valuta_base: str, oggi: date,
          storico: dict[str, dict[date, float]] | None = None) -> dict:
    if p.sottostante:
        return _riga_certificato(p, quotazioni, valuta_base, oggi, (storico or {}).get(p.sottostante))
    q = _prezzo(quotazioni, p.ticker, oggi)
    riga = {**p.model_dump(), "prezzo": q.prezzo if q else None, "data_prezzo": q.data if q else None,
            "valore": None, "pnl": None, "peso_pct": None, "errore": None}
    if not q:
        return {**riga, "errore": "quotazione assente o non valida"}
    return _importi(p, riga, q.prezzo, quotazioni, valuta_base, oggi)


def _feriali_tra(a: date, b: date) -> int:
    """Giorni feriali strettamente compresi tra a e b."""
    n, g = 0, a
    while True:
        g = date.fromordinal(g.toordinal() + 1)
        if g >= b:
            return n
        n += g.weekday() < 5


def leva_giornaliera(p: Posizione, chiusure: dict[date, float], oggi: date) -> tuple[float, int] | None:
    """Prezzo di un certificato a leva fissa ricalcolata ogni giorno: carico × Π(1 + leva × r_giorno), dove r è il
    rendimento chiusura su chiusura del sottostante dal giorno del carico. Restituisce (prezzo, giorni feriali senza
    chiusura nel mezzo) oppure None se manca la base. La base è prezzo_sottostante_carico se c'è, altrimenti la
    chiusura del giorno del carico. Con dei buchi il rendimento di più giorni si applica in un colpo solo (stima
    meno severa del decadimento): il numero di giorni mancanti si dichiara."""
    if p.data_carico is None or p.prezzo_medio_carico is None:
        return None
    serie = sorted((g, v) for g, v in chiusure.items() if p.data_carico <= g <= oggi and v > 0)
    base = p.prezzo_sottostante_carico
    if base is None:
        if not serie or serie[0][0] != p.data_carico:
            return None
        base = serie[0][1]
    fattore, prima, giorno_prima, buchi = 1.0, base, p.data_carico, 0
    for g, v in serie:
        if g == p.data_carico:
            if p.prezzo_sottostante_carico is None:
                continue  # la base è proprio questa chiusura
        else:
            buchi += _feriali_tra(giorno_prima, g)
        fattore *= max(0.0, 1 + p.leva * (v / prima - 1))
        prima, giorno_prima = v, g
    return p.prezzo_medio_carico * fattore, buchi


def _riga_certificato(p: Posizione, quotazioni: dict[str, Quotazione], valuta_base: str, oggi: date,
                      chiusure: dict[date, float] | None = None) -> dict:
    """Prima scelta: leva ricalcolata ogni giorno (`leva_giornaliera`, serve data_carico e lo storico delle
    chiusure). Riserva: stima lineare carico × (1 + leva × rendimento dal carico), mai sotto zero, che ignora il
    decadimento. Senza base vale il costo. Ignora sempre il cambio di un sottostante in altra valuta e i costi: è una
    stima per il rischio, non il prezzo di borsa."""
    riga = {**p.model_dump(), "prezzo": None, "data_prezzo": None, "valore": None, "pnl": None,
            "peso_pct": None, "errore": None, "stima": None, "esposizione_sottostante": None}
    if p.prezzo_medio_carico is None:
        return {**riga, "errore": "certificato senza prezzo di carico"}
    if p.estinto is not None:
        riga.update(prezzo=0.0, stima=f"estinto il {p.estinto.isoformat()}", data_prezzo=p.estinto.isoformat())
        riga = _importi(p, riga, 0.0, quotazioni, valuta_base, oggi, zero_ammesso=True)
        if riga["valore"] is not None:
            riga["esposizione_sottostante"] = 0.0
        return riga
    q = _prezzo(quotazioni, p.sottostante, oggi)
    chiusure = dict(chiusure or {})
    if q:
        chiusure[date.fromisoformat(q.data)] = q.prezzo
    giornaliera = leva_giornaliera(p, chiusure, oggi) if q else None
    if giornaliera is not None:
        prezzo, buchi = giornaliera
        stima = "leva ricalcolata ogni giorno" + (f" ({buchi} giorni senza chiusura)" if buchi else "")
        riga["data_prezzo"] = q.data
    elif p.prezzo_sottostante_carico is None or not q:
        prezzo, stima = p.prezzo_medio_carico, "al costo"
    else:
        rend = q.prezzo / p.prezzo_sottostante_carico - 1
        prezzo, stima = max(0.0, p.prezzo_medio_carico * (1 + p.leva * rend)), "lineare dal sottostante"
        riga["data_prezzo"] = q.data
    riga.update(prezzo=prezzo, stima=stima)
    riga = _importi(p, riga, prezzo, quotazioni, valuta_base, oggi, zero_ammesso=True)
    if riga["valore"] is not None:
        riga["esposizione_sottostante"] = riga["valore"] * p.leva
    return riga


def _importi(p: Posizione, riga: dict, prezzo: float, quotazioni: dict[str, Quotazione], valuta_base: str,
             oggi: date, zero_ammesso: bool = False) -> dict:
    cambio = 1.0
    if p.valuta != valuta_base:
        coppia = f"{valuta_base}{p.valuta}=X"
        fx = _prezzo(quotazioni, coppia, oggi)
        if not fx:
            return {**riga, "errore": f"cambio {coppia} assente o non valido"}
        cambio = fx.prezzo
        riga.update(coppia=coppia, cambio=cambio, data_cambio=fx.data)
    valore = p.quantita * prezzo / cambio
    pnl = None
    if p.prezzo_medio_carico is not None:
        pnl = p.quantita * (prezzo - p.prezzo_medio_carico) / cambio
    if (valore == 0 and not zero_ammesso) or not math.isfinite(valore) or (pnl is not None and not math.isfinite(pnl)):
        return {**riga, "errore": "importo fuori scala"}
    return {**riga, "valore": valore, "pnl": pnl}


def valuta(posizioni: list[Posizione], quotazioni: dict[str, Quotazione],
           valuta_base: str, oggi: date, storico: dict[str, dict[date, float]] | None = None) -> dict:
    """Valori con segno. Il denominatore lordo resta significativo anche a netto zero. `storico` (chiusure per
    simbolo) serve solo ai certificati con data_carico."""
    righe = [_riga(p, quotazioni, valuta_base, oggi, storico) for p in posizioni]
    completo = all(r["valore"] is not None for r in righe)
    book = {"data": oggi.isoformat(), "valuta_base": valuta_base, "posizioni": righe,
            "completo": completo, "valore": None, "valore_lordo": None, "pnl": None,
            "esposizioni": {}, "concentrazione": None}
    if not completo or not righe:
        return book

    lordo = math.fsum(abs(r["valore"]) for r in righe)
    book["valore_lordo"] = round(lordo, 2)
    book["valore"] = round(math.fsum(r["valore"] for r in righe), 2)
    if all(r["pnl"] is not None for r in righe):
        book["pnl"] = round(math.fsum(r["pnl"] for r in righe), 2)

    for riga in righe:
        riga["peso_pct"] = riga["valore"] / lordo * 100 if lordo else 0.0
    for chiave in ("gruppo", "valuta", "asset_class"):
        gruppi = {}
        for riga in righe:
            gruppo = gruppi.setdefault(riga[chiave], {"valore": 0.0, "peso_pct": 0.0, "lordo_pct": 0.0})
            gruppo["valore"] += riga["valore"]
            gruppo["peso_pct"] += riga["peso_pct"]
            gruppo["lordo_pct"] += abs(riga["peso_pct"])
        book["esposizioni"][chiave] = gruppi

    maggiori = sorted(righe, key=lambda r: -abs(r["valore"]))[:5]
    book["concentrazione"] = {
        "hhi": math.fsum((r["peso_pct"] / 100) ** 2 for r in righe),
        "top5": [r["ticker"] for r in maggiori],
        "top5_pct": math.fsum(abs(r["peso_pct"]) for r in maggiori),
    }
    return book


def ultimo(config: Config) -> dict:
    posizioni = carica(config)
    percorso = config.cartella_dati / "ultimo.json"
    if not posizioni:
        return valuta([], {}, base(config), date.today())
    if not percorso.is_file():
        raise FileNotFoundError("Pacchetto dati assente, esegui desk dati")
    dati = json.loads(percorso.read_text(encoding="utf-8"))
    quotazioni = {
        t: Quotazione(q.get("ticker", t), prezzo=q.get("prezzo"), data=q.get("data"),
                      errore=q.get("errore"))
        for t, q in dati["quotazioni"].items() if q
    }
    giorno = date.fromisoformat(dati["data"])
    return valuta(posizioni, quotazioni, base(config), giorno, storico_sottostanti(config, posizioni, giorno))


FILE_SOTTOSTANTI = "sottostanti.json"


def _con_data_carico(posizioni: list[Posizione]) -> dict[str, date]:
    """Sottostante → prima data di carico tra i certificati che la dichiarano."""
    simboli: dict[str, date] = {}
    for p in posizioni:
        if p.sottostante and p.data_carico:
            simboli[p.sottostante] = min(p.data_carico, simboli.get(p.sottostante, p.data_carico))
    return simboli


def storico_sottostanti(config: Config, posizioni: list[Posizione], oggi: date) -> dict[str, dict[date, float]]:
    """Chiusure dei sottostanti dei certificati con data_carico: prima dal file `dati/sottostanti.json` (scaricato
    in Actions da `aggiorna_sottostanti`), poi dai pacchetti giornalieri salvati, che hanno la precedenza."""
    simboli = _con_data_carico(posizioni)
    if not simboli:
        return {}
    from .punteggi import _storico

    file = config.cartella_dati / FILE_SOTTOSTANTI
    salvato = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    storico: dict[str, dict[date, float]] = {
        s: {date.fromisoformat(g): float(v) for g, v in salvato.get(s, {}).items()} for s in simboli}
    for s, serie in _storico(config.cartella_dati, oggi, set(simboli))[0].items():
        storico.setdefault(s, {}).update(serie)
    return storico


def aggiorna_sottostanti(config: Config, posizioni: list[Posizione], scarica) -> list[str]:
    """Scarica le chiusure dei sottostanti dal giorno di carico e le salva in `dati/sottostanti.json`.
    `scarica(simbolo, dal)` restituisce {data: chiusura}. Un errore su un simbolo non blocca gli altri:
    restituisce gli errori."""
    simboli = _con_data_carico(posizioni)
    if not simboli:
        return []
    file = config.cartella_dati / FILE_SOTTOSTANTI
    salvato = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    errori = []
    for s, dal in simboli.items():
        try:
            serie = scarica(s, dal)
        except Exception as e:  # la fonte gratuita a volte fallisce
            errori.append(f"{s}: {str(e)[:120]}")
            continue
        salvato[s] = {**salvato.get(s, {}),
                      **{g.isoformat(): round(float(v), 6) for g, v in serie.items() if g >= dal and v > 0}}
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({s: dict(sorted(v.items())) for s, v in sorted(salvato.items())}, indent=1),
                    encoding="utf-8")
    return errori


def _numero(v: float | None, cifre: int = 2) -> str:
    return "n.d." if v is None else f"{v:,.{cifre}f}".translate(str.maketrans(",.", ".,"))


def testo(book: dict, *, dettagli: bool = False) -> str:
    if book.get("errore"):
        return f"Book non disponibile. {book['errore']}."
    if not book.get("posizioni"):
        return "Nessuna posizione dichiarata."
    valuta_base = book["valuta_base"]
    righe = [f"Pacchetto del {book['data']} · importi in {valuta_base}"]
    if book["completo"]:
        c = book["concentrazione"]
        righe.extend([
            f"Valore netto {_numero(book['valore'])} · lordo {_numero(book['valore_lordo'])} · "
            f"P&L a cambi correnti {_numero(book['pnl'])}",
            f"Posizioni principali per peso assoluto ({_numero(c['top5_pct'], 1)}%) "
            f"{', '.join(c['top5'])} · HHI {_numero(c['hhi'], 4)}",
        ])
    else:
        errori = [f"{r['ticker']} ({r['errore']})" for r in book["posizioni"] if r["errore"]]
        righe.append("Valutazione incompleta. " + ", ".join(errori) + ". Esegui desk dati per aggiornare i prezzi.")
    if dettagli:
        righe.append("\n| Titolo | Quantità | Carico medio | Prezzo | Valuta | Chiusura | Valore | Peso % sul lordo | P&L |\n"
                     "|---|---:|---:|---:|---|---|---:|---:|---:|")
        for r in book["posizioni"]:
            quantita = f"{r['quantita']:.15g}".replace(".", ",")
            righe.append(f"| {r['ticker']} | {quantita} | {_numero(r['prezzo_medio_carico'], 4)} | "
                         f"{'≈' if r.get('stima') else ''}{_numero(r['prezzo'], 4)} | "
                         f"{r['valuta']} | {r['data_prezzo'] or 'n.d.'} | {_numero(r['valore'])} | "
                         f"{_numero(r['peso_pct'])} | {_numero(r['pnl'])} |")
        certificati = [r for r in book["posizioni"] if r.get("stima")]
        if certificati:
            righe.append("\n≈ prezzo stimato per i certificati a leva (non è la quotazione di borsa)")
            for r in certificati:
                righe.append(f"- {r['ticker']}: {r['leva']:+g}x su {r['sottostante']}, stima {r['stima']}, "
                             f"esposizione al sottostante {_numero(r['esposizione_sottostante'])}")
        for chiave, gruppi in book["esposizioni"].items():
            righe.append(f"\nEsposizione per {chiave.replace('_', ' ')}")
            for nome, gruppo in gruppi.items():
                righe.append(f"- {nome} · {_numero(gruppo['valore'])} "
                             f"· peso netto {_numero(gruppo['peso_pct'])}% · lordo {_numero(gruppo['lordo_pct'])}%")
    return "\n".join(righe)
