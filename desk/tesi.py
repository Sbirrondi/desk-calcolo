"""Registro delle tesi: un file YAML per tesi nella cartella tesi/."""

from __future__ import annotations

import re
from datetime import date, timedelta
from enum import Enum
from pathlib import Path
from typing import Iterable

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from .config import leggi_yaml


class Direzione(str, Enum):
    long = "long"
    short = "short"
    neutrale = "neutrale"


class Stato(str, Enum):
    bozza = "bozza"            # proposta dall'analista, non ancora approvata da te
    attiva = "attiva"          # tesi su cui stai lavorando o sei posizionato
    in_revisione = "in_revisione"
    chiusa = "chiusa"          # chiusa per scelta (obiettivo raggiunto, cambio idea...)
    invalidata = "invalidata"  # è scattata una condizione di invalidazione
    # 22/12: tesi del desk che non batte il caso di almeno 3 punti (dopo il critico). Resta aperta e la pagella la
    # giudica alla data, ma non è un'idea da eseguire né da mettere in vetrina.
    osservazione = "osservazione"


STATI_APERTI = {Stato.bozza, Stato.attiva, Stato.in_revisione, Stato.osservazione}


_CLASSI = {"azione": "azioni", "azioni": "azioni", "equity": "azioni", "materie_prime": "materie prime"}
_ETF_MACRO = {"SPY", "QQQ", "IWM", "TLT", "IEF", "GLD", "EEM", "UUP"}


def classe(ticker: str, scritta: str | None) -> str | None:
    """B-298: la classe scritta in un modo solo; se manca, un titolo che non è un simbolo di mercato né un ETF macro è
    un'azione. Senza, la tesi resta fuori da schede Società, multipli e DCF."""
    c = (scritta or "").strip()
    if c:
        return _CLASSI.get(c.lower(), c)
    if ticker.startswith("^") or ticker.endswith(("=X", "=F", "-USD")) or ticker in _ETF_MACRO:
        return None
    return "azioni"


class Catalizzatore(BaseModel):
    descrizione: str
    data: date | None = None


class Livelli(BaseModel):
    obiettivo: float | None = None
    stop_tesi: float | None = None
    # Obiettivo scritto all'apertura, se poi corretto (22/12): la pagella giudica su questo, la correzione non dà vantaggi.
    obiettivo_iniziale: float | None = None

    @field_validator("obiettivo", "stop_tesi", mode="before")
    @classmethod
    def _zero_e_vuoto(cls, v):
        # 0 o stringa vuota = "non stimato"
        if v in (None, "", 0, 0.0):
            return None
        return v


class UscitaListino(BaseModel):
    """B-238: il titolo esce dal listino prima della verifica (fusione chiusa). `prezzo` = corrispettivo incassato
    per azione, nella valuta della tesi; da quel giorno la pagella giudica su questo prezzo."""
    data: date
    prezzo: float = Field(gt=0)
    nota: str | None = None


class Fusione(BaseModel):
    """B-239: tesi su una società sotto offerta. `offerta` = corrispettivo per azione, `rottura` = prezzo atteso se
    l'operazione salta (di solito l'ultima chiusura non influenzata), entrambi nella valuta della tesi."""
    offerta: float = Field(gt=0)
    rottura: float = Field(gt=0)

    @model_validator(mode="after")
    def _rottura_sotto_offerta(self):
        if self.rottura >= self.offerta:
            raise ValueError("il prezzo di rottura deve stare sotto l'offerta")
        return self


class VoceDiario(BaseModel):
    data: date
    nota: str
    prezzo: float | None = None


class Tesi(BaseModel):
    id: str
    ticker: str
    titolo: str
    direzione: Direzione = Direzione.long
    stato: Stato = Stato.bozza
    convinzione: int = Field(3, ge=1, le=5)
    orizzonte_mesi: int = 12
    aperta_il: date = Field(default_factory=date.today)
    prezzo_riferimento: float | None = None
    prezzo_medio_carico: float | None = None  # facoltativo: il tuo prezzo medio se hai una posizione
    valuta: str = "USD"
    tesi: str = ""
    perche_il_mercato_sbaglia: str = ""
    catalizzatori: list[Catalizzatore] = Field(default_factory=list)
    rischi: list[str] = Field(default_factory=list)
    invalidazione: list[str] = Field(default_factory=list)
    livelli: Livelli = Field(default_factory=Livelli)
    revisione_ogni_giorni: int = 30
    prossima_revisione: date | None = None
    fonte: str = "manuale"
    diario: list[VoceDiario] = Field(default_factory=list)
    probabilita: float | None = Field(default=None, ge=0, le=1, strict=True)
    # 22/12: probabilità scritta prima di una correzione (es. dopo una notizia contro la tesi). La pagella giudica
    # su questa, così abbassare la p dopo i fatti non migliora il Brier. Il motivo va nel diario.
    probabilita_iniziale: float | None = Field(default=None, ge=0, le=1)
    # B-041b: probabilità di toccare prima l'obiettivo calcolata da `desk livelli` sul blocco ```paper``` della nota
    # (volatilità con i gap, spinta zero); sta accanto a `probabilita` dell'analista e non la sostituisce
    probabilita_codice: float | None = Field(default=None, ge=0, le=1)
    # 22/12: probabilità della condizione per una passeggiata casuale senza deriva (volatilità storica 250 sedute,
    # stop compreso), calcolata dal codice: la p della tesi deve superarla di almeno 0,03 (`desk tesi stato`)
    probabilita_caso: float | None = Field(default=None, ge=0, le=1)
    # 22/12: ogni punto sopra il caso con motivo e fonte datata, es. «+4: guida 2027 sopra il consenso (28/1/2026)»
    dal_caso: list[str] = Field(default_factory=list)
    # 22/12: per le long, scritto da `desk tesi vantaggi --scrivi` (desk/valore_tesi.py): vantaggio sul caso e sulla
    # long cieca a deriva 8%, valore atteso in euro al netto dei costi con la p del desk e con la long cieca
    vantaggi: dict | None = None
    # 22/12 (B-217): scritto da `desk tesi netto --scrivi` (desk/valore_netto.py): valore atteso dopo tasse italiane,
    # commissioni e cambio, contro lo stesso capitale nel solo nucleo, e la p che servirebbe per superarlo
    netto: dict | None = None
    # B-058/B-081: la stessa probabilità con GJR-GARCH (volatilità di oggi e code vere), per la calibrazione
    probabilita_gjr: float | None = Field(default=None, ge=0, le=1)
    data_verifica: date | None = None
    # B-240: dividendo per azione atteso prima della data di verifica (per il caso): la condizione è sul prezzo
    dividendo_atteso: float | None = Field(default=None, ge=0)
    # B-243: False se la p del desk è stata scritta senza contare lo stacco (tutte le tesi prima del 23/12): il caso si
    # calcola allora senza dividendo, alla pari con la p; il dividendo resta per il valore atteso in euro
    dividendo_nella_p: bool = True
    fusione: Fusione | None = None  # B-239: il caso è la p implicita nello spread
    uscita_listino: UscitaListino | None = None  # B-238: ritiro dal listino prima della verifica
    # Controllo del bias del 20/12: obiettivo medio degli analisti alla data di apertura, stessa valuta e stessa
    # quotazione del prezzo di riferimento. La pagella misura chi si avvicina di più al prezzo finale.
    obiettivo_consenso: float | None = Field(default=None, gt=0)
    autore: str | None = None
    condizione_successo: str | None = None
    asset_class: str | None = None
    # 22/12: con che cosa la si eseguirebbe da un conto UE quando il ticker è un ETF USA (UCITS, opzioni, micro
    # future); i livelli restano sul ticker. Mappa in config/equivalenti_ue.yaml.
    strumento_ue: str | None = None
    # facoltativi, per la scheda «Società» del cruscotto
    caso_toro: list[str] = Field(default_factory=list)   # 2-4 frasi brevi, ciascuna con un numero o un fatto
    caso_orso: list[str] = Field(default_factory=list)   # il miglior caso contrario
    dossier: str | None = None                           # percorso dell'analisi lunga, es. analisi/claude/....md

    @field_validator("ticker")
    @classmethod
    def _maiuscolo(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("prezzo_riferimento", "prezzo_medio_carico", mode="before")
    @classmethod
    def _zero_e_vuoto(cls, v):
        if v in (None, "", 0, 0.0):
            return None
        return v

    def model_post_init(self, __context) -> None:
        self.asset_class = classe(self.ticker, self.asset_class)
        if self.prossima_revisione is None:
            self.prossima_revisione = self.aperta_il + timedelta(days=self.revisione_ogni_giorni)

    @property
    def aperta(self) -> bool:
        return self.stato in STATI_APERTI


def crea_id(ticker: str, direzione: str, giorno: date | None = None) -> str:
    giorno = giorno or date.today()
    pulito = re.sub(r"[^a-z0-9]+", "-", ticker.lower()).strip("-")
    return f"{giorno.isoformat()}-{pulito}-{direzione}"


class Registro:
    """Legge e scrive le tesi come file YAML leggibili e modificabili a mano."""

    def __init__(self, cartella: Path):
        self.cartella = Path(cartella)

    def _percorso(self, id_tesi: str) -> Path:
        return self.cartella / f"{id_tesi}.yaml"

    def tutte(self) -> list[Tesi]:
        if not self.cartella.exists():
            return []
        tesi = []
        for f in sorted(self.cartella.glob("*.yaml")):
            if f.name.startswith("_"):
                continue  # modelli e file di servizio
            dati = leggi_yaml(f.read_text(encoding="utf-8")) or {}
            tesi.append(Tesi.model_validate(dati))
        return tesi

    def aperte(self) -> list[Tesi]:
        return [t for t in self.tutte() if t.aperta]

    def per_ticker(self, ticker: str) -> list[Tesi]:
        ticker = ticker.upper()
        return [t for t in self.tutte() if t.ticker == ticker]

    def carica(self, id_tesi: str) -> Tesi:
        percorso = self._percorso(id_tesi)
        if not percorso.exists():
            raise FileNotFoundError(f"Nessuna tesi con id '{id_tesi}' in {self.cartella}")
        return Tesi.model_validate(leggi_yaml(percorso.read_text(encoding="utf-8")))

    def esiste(self, id_tesi: str) -> bool:
        return self._percorso(id_tesi).exists()

    def crea(self, tesi: Tesi) -> Path:
        """Salva una tesi nuova; rifiuta un id già presente, per non perdere stato e diario."""
        if self.esiste(tesi.id):
            raise FileExistsError(
                f"La tesi '{tesi.id}' esiste già: aggiungi una nota al diario invece di ricrearla")
        return self.salva(tesi)

    def salva(self, tesi: Tesi) -> Path:
        self.cartella.mkdir(parents=True, exist_ok=True)
        percorso = self._percorso(tesi.id)
        extra: dict = {}
        if percorso.exists():
            prima = self.carica(tesi.id)
            # Campi scritti a mano che il modello non conosce (es. `base`, `taglia_eur` delle tesi valore): si tengono
            scritti = leggi_yaml(percorso.read_text(encoding="utf-8")) or {}
            extra = {k: v for k, v in scritti.items() if k not in Tesi.model_fields}
            if prima.probabilita is not None and prima.stato != Stato.bozza:
                campi = ("ticker", "aperta_il", "probabilita", "data_verifica",
                         "autore", "asset_class", "condizione_successo", "invalidazione")
                if tesi.stato == Stato.bozza or any(getattr(prima, k) != getattr(tesi, k) for k in campi):
                    raise ValueError("Previsione già dichiarata: crea una nuova tesi")
        dati = tesi.model_dump(mode="json") | extra
        percorso.write_text(
            yaml.safe_dump(dati, allow_unicode=True, sort_keys=False, width=100),
            encoding="utf-8",
        )
        return percorso

    def aggiungi_nota(self, id_tesi: str, nota: str, prezzo: float | None = None,
                      giorno: date | None = None) -> Tesi:
        tesi = self.carica(id_tesi)
        giorno = giorno or date.today()
        tesi.diario.append(VoceDiario(data=giorno, nota=nota, prezzo=prezzo))
        fissata = tesi.prossima_revisione
        nuova = giorno + timedelta(days=tesi.revisione_ogni_giorni)
        # Una rilettura fissata subito dopo un evento ancora da venire (i conti, un voto) resta dov'è
        if not (fissata and fissata < nuova and any(
                c.data and giorno < c.data <= fissata for c in tesi.catalizzatori)):
            tesi.prossima_revisione = nuova
        self.salva(tesi)
        return tesi

    def cambia_stato(self, id_tesi: str, stato: Stato, motivo: str = "",
                     giorno: date | None = None) -> Tesi:
        tesi = self.carica(id_tesi)
        giorno = giorno or date.today()
        vecchio = tesi.stato.value
        tesi.stato = stato
        tesi.diario.append(VoceDiario(
            data=giorno, nota=f"Stato: {vecchio} -> {stato.value}. {motivo}".strip()))
        self.salva(tesi)
        return tesi


# ---------------------------------------------------------------------------
# Controlli automatici (usati dal brief e da `desk tesi controlla`)
# ---------------------------------------------------------------------------

class Allarme(BaseModel):
    id_tesi: str
    ticker: str
    tipo: str      # obiettivo | stop | revisione | catalizzatore
    messaggio: str


OBIETTIVO_MINIMO_OSSERVAZIONE = 0.03


def obiettivo_gia_vicino(stato: str | None, direzione: str | None, riferimento: float | None,
                         obiettivo: float | None) -> bool:
    """Tesi in osservazione col valore stimato già raggiunto, o a meno del 3%, il giorno in cui è nata: non c'è
    posizione né strada da fare, quindi «ha raggiunto l'obiettivo» non è una notizia (B-269; Seduta e Plancia: B-271)."""
    if stato != Stato.osservazione.value or not riferimento or obiettivo is None:
        return False
    strada = obiettivo / riferimento - 1 if direzione == Direzione.long.value else 1 - obiettivo / riferimento
    return strada < OBIETTIVO_MINIMO_OSSERVAZIONE


def _obiettivo_gia_vicino(t: Tesi) -> bool:
    return obiettivo_gia_vicino(t.stato.value, t.direzione.value, t.prezzo_riferimento, t.livelli.obiettivo)


def controlla(tesi: Iterable[Tesi], prezzi: dict[str, float | None],
              oggi: date | None = None, giorni_catalizzatori: int = 7) -> list[Allarme]:
    oggi = oggi or date.today()
    allarmi: list[Allarme] = []
    for t in tesi:
        if not t.aperta:
            continue
        p = prezzi.get(t.ticker)
        ob, stop = t.livelli.obiettivo, t.livelli.stop_tesi
        if p is not None and t.direzione != Direzione.neutrale:
            rialzo = t.direzione == Direzione.long
            if ob is not None and not _obiettivo_gia_vicino(t) and ((rialzo and p >= ob) or (not rialzo and p <= ob)):
                allarmi.append(Allarme(id_tesi=t.id, ticker=t.ticker, tipo="obiettivo",
                    messaggio=f"{t.ticker} a {p:.2f} ha raggiunto l'obiettivo {ob:.2f}: rivedi la tesi"))
            if stop is not None and ((rialzo and p <= stop) or (not rialzo and p >= stop)):
                allarmi.append(Allarme(id_tesi=t.id, ticker=t.ticker, tipo="stop",
                    messaggio=f"{t.ticker} a {p:.2f} ha superato il livello di stop tesi {stop:.2f}"))
        if t.prossima_revisione and t.prossima_revisione <= oggi:
            allarmi.append(Allarme(id_tesi=t.id, ticker=t.ticker, tipo="revisione",
                messaggio=f"Revisione della tesi {t.ticker} scaduta il {t.prossima_revisione.isoformat()}"))
        for c in t.catalizzatori:
            if c.data and oggi <= c.data <= oggi + timedelta(days=giorni_catalizzatori):
                allarmi.append(Allarme(id_tesi=t.id, ticker=t.ticker, tipo="catalizzatore",
                    messaggio=f"{t.ticker}: {c.descrizione} il {c.data.isoformat()}"))
    return allarmi


def da_proposta(proposta: dict, fonte: str = "analista_azionario",
                giorno: date | None = None) -> Tesi:
    """Trasforma il blocco YAML `proposta_tesi` dell'analista in una tesi in bozza."""
    giorno = giorno or date.today()
    dati = dict(proposta)
    direzione = str(dati.get("direzione", "long")).lower()
    dati.setdefault("id", crea_id(str(dati.get("ticker", "x")), direzione, giorno))
    dati["direzione"] = direzione
    dati["stato"] = Stato.bozza.value
    dati["aperta_il"] = giorno
    dati["fonte"] = fonte
    dati.setdefault("diario", [{"data": giorno, "nota": "Proposta dall'analista azionario."}])
    return Tesi.model_validate(dati)
