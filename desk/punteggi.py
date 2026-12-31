"""Verifica delle previsioni con sole chiusure archiviate dal desk."""

from __future__ import annotations

import json
import logging
import os
import math
import operator
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from . import eventi_societari
from .config import Config
from .tesi import Registro, Stato, Tesi, VoceDiario

log = logging.getLogger(__name__)

_OPERATORI = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le,
              "sopra": operator.gt, "sotto": operator.lt}
_CONDIZIONE = re.compile(
    r"chiusura\s*(>=|<=|>|<|sopra|sotto)\s*(\d+(?:[.,]\d+)?)(\s+entro la data)?",
    re.IGNORECASE,
)
# Forma in italiano scritta dagli analisti: «AAOI chiude il 31/3/2027 sopra 34,99 $ (nota)». La data, se c'è, deve
# coincidere con data_verifica; i numeri all'italiana (1.214,80) si leggono; una parentesi finale è un commento.
_CONDIZIONE_FRASE = re.compile(
    r"\S.*?\bchiude(?:\s+il\s+(\d{1,2})/(\d{1,2})/(\d{4}))?\s+(sopra|sotto)\s+(\d[\d.]*(?:,\d+)?)"
    r"\s*(?:\$|€|£|USD|EUR)?(\s+entro la data)?\s*(?:\([^)]*\))?",
    re.IGNORECASE,
)

# Fascia per le tesi neutrali: «KTOS chiude il 17/12/2027 tra 26,40 e 48 $». Si giudica solo alla data di verifica.
_CONDIZIONE_FASCIA = re.compile(
    r"\S.*?\bchiude(?:\s+il\s+(\d{1,2})/(\d{1,2})/(\d{4}))?\s+tra\s+(\d[\d.]*(?:,\d+)?)\s*(?:\$|€|£|USD|EUR)?"
    r"\s+e\s+(\d[\d.]*(?:,\d+)?)\s*(?:\$|€|£|USD|EUR)?\s*(?:\([^)]*\))?",
    re.IGNORECASE,
)

# Confronto con la media mobile delle chiusure: «SPY chiude il 29/1/2027 sotto la media delle ultime 200 chiusure»,
# oppure la forma lunga «la chiusura … di SPY del 29/1/2027 è sotto la media delle ultime 200 chiusure …». Si giudica
# solo alla data di verifica, sulla chiusura di quel giorno e le N−1 sedute prima; serve la storia lunga
# (`dati/mercato/chiusure.json`, chiusure non aggiustate del repo pubblico).
_CONDIZIONE_MEDIA = re.compile(
    r"\b(?:chiude|chiusura\b.*?\bdel)\s+(?:il\s+)?(\d{1,2})/(\d{1,2})/(\d{4})\s+(?:è\s+)?(sopra|sotto)\s+la\s+media"
    r"\s+delle\s+ultime\s+(\d+)\s+chiusure",
    re.IGNORECASE | re.DOTALL,
)


def _numero(testo: str) -> float:
    if "," in testo:  # all'italiana: il punto separa le migliaia
        testo = testo.replace(".", "").replace(",", ".")
    return float(testo)


def interpreta(condizione: str | None, data_verifica: date | None = None) -> tuple | None:
    """(operatore, soglia, entro la data) se il codice sa verificare la condizione, altrimenti None.
    Per una fascia l'operatore è «tra» e la soglia è la coppia (minimo, massimo)."""
    testo = (condizione or "").strip()
    if m := _CONDIZIONE.fullmatch(testo):
        op, livello, entro = m.groups()
        return op.lower(), _numero(livello), bool(entro)
    if m := _CONDIZIONE_FRASE.fullmatch(testo):
        giorno, mese, anno, op, livello, entro = m.groups()
        if anno and data_verifica and date(int(anno), int(mese), int(giorno)) != data_verifica:
            return None
        return op.lower(), _numero(livello), bool(entro)
    if m := _CONDIZIONE_FASCIA.fullmatch(testo):
        giorno, mese, anno, basso, alto = m.groups()
        if anno and data_verifica and date(int(anno), int(mese), int(giorno)) != data_verifica:
            return None
        basso, alto = _numero(basso), _numero(alto)
        if not (math.isfinite(basso) and math.isfinite(alto) and basso < alto):
            return None
        return "tra", (basso, alto), False
    if m := _CONDIZIONE_MEDIA.search(testo):
        giorno, mese, anno, op, n = m.groups()
        if data_verifica and date(int(anno), int(mese), int(giorno)) != data_verifica:
            return None
        if int(n) < 2:
            return None
        return f"{op.lower()}_media", int(n), False
    return None


def media_alla_seduta(prezzi: dict[date, float], seduta: date, n: int) -> float:
    """Media delle ultime `n` chiusure fino a `seduta` inclusa."""
    giorni = sorted(g for g in prezzi if g <= seduta)[-n:]
    if len(giorni) < n:
        raise ValueError(f"servono {n} chiusure fino al {seduta}, ce ne sono {len(giorni)}")
    return sum(prezzi[g] for g in giorni) / n


def _storico(cartella: Path, oggi: date, simboli: set[str]):
    """Il pacchetto del lunedì può contenere la chiusura del venerdì."""
    prezzi = defaultdict(dict)
    provvisori = defaultdict(set)
    regimi = {}
    file = sorted((cartella / "giornalieri").glob("*.json"))
    ultimo = cartella / "ultimo.json"
    if ultimo.is_file():
        file.append(ultimo)
    for percorso in file:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
        giorno = date.fromisoformat(dati["data"])
        if giorno > oggi:
            continue
        regime = dati.get("regime")
        if isinstance(regime, dict) and regime.get("disponibile") and regime.get("nome"):
            regimi[giorno] = regime["nome"]
        for ticker, q in dati["quotazioni"].items():
            if ticker not in simboli or not q or q.get("errore") or q.get("ticker", ticker) != ticker:
                continue
            valore = q.get("prezzo")
            if type(valore) not in (int, float) or not math.isfinite(valore) or valore <= 0:
                continue
            try:
                seduta = date.fromisoformat(q["data"])
            except (KeyError, ValueError, TypeError):
                continue
            if seduta <= giorno:
                prezzi[ticker][seduta] = valore
                (provvisori[ticker].add if seduta == giorno else provvisori[ticker].discard)(seduta)
    _aggiungi_storia_lunga(prezzi, cartella, oggi, simboli, provvisori=provvisori)
    return prezzi, regimi


FILE_STORIA_LUNGA = Path("mercato") / "chiusure.json"


def _aggiungi_storia_lunga(prezzi, cartella: Path, oggi: date, simboli: set[str], dati: dict | None = None,
                           provvisori: dict[str, set[date]] | None = None) -> None:
    """Riempie le sedute che l'archivio del mattino non ha con le chiusure non aggiustate del repo pubblico
    (`dati/mercato/chiusure.json`, ~2 anni): servono alle condizioni sulla media mobile. Le chiusure del mattino
    restano quelle che fanno fede dove ci sono, tranne i `provvisori`: un prezzo datato lo stesso giorno del pacchetto
    è preso a seduta aperta (petrolio 22/12: 81,35 $ al mattino, 84,34 $ in chiusura) e cede alla chiusura vera (B-321).
    Senza file locale, con `DESK_FONTE=pubblica` (ponte nel container)
    o `DESK_STORIA_LUNGA=pubblica` (workflow della pagella) si legge dal raw del repo pubblico."""
    if dati is None:
        percorso = cartella / FILE_STORIA_LUNGA
        if percorso.is_file():
            dati = json.loads(percorso.read_text(encoding="utf-8"))
        elif "pubblica" in (os.environ.get("DESK_FONTE"), os.environ.get("DESK_STORIA_LUNGA")):  # pragma: no cover
            from .mercato_pubblico import FontePubblica

            try:
                dati = FontePubblica().dati
            except Exception as e:  # noqa: BLE001 - la pagella non si ferma per la storia lunga
                log.warning("Storia lunga pubblica non disponibile: %s", e)
                return
        else:
            return
    for ticker in simboli:
        serie = ((dati.get("simboli") or {}).get(ticker) or {}).get("chiusure") or {}
        for g, v in serie.items():
            try:
                seduta = date.fromisoformat(g)
            except ValueError:
                continue
            nuova = seduta not in prezzi[ticker] or seduta in (provvisori or {}).get(ticker, ())
            if seduta <= oggi and nuova and isinstance(v, (int, float)) and v > 0 \
                    and math.isfinite(v):
                prezzi[ticker][seduta] = float(v)


_CRYPTO = {"BTC-USD", "ETH-USD"}


def _seduta_di_verifica(t: Tesi, fine: date, prezzi: dict[date, float]) -> date:
    """La chiusura della data di verifica; se quel giorno la borsa era chiusa (weekend, oppure festivo: manca solo
    quel giorno tra due chiusure consecutive) vale l'ultima seduta prima."""
    if fine in prezzi:
        return fine
    prima = max((g for g in prezzi if t.aperta_il < g < fine), default=None)
    if prima is None or t.ticker in _CRYPTO:
        raise ValueError(f"manca la chiusura del {fine}")
    mancanti = [prima + timedelta(days=i) for i in range(1, (fine - prima).days + 1)]
    feriali = [g for g in mancanti if g.weekday() < 5]
    if not feriali:  # weekend
        return prima
    dopo = min((g for g in prezzi if g > fine), default=None)
    if feriali == [fine] and dopo is not None and all(
            g.weekday() >= 5 for g in (fine + timedelta(days=i) for i in range(1, (dopo - fine).days))):
        return prima  # festivo: una sola seduta mancante, chiusure ai due lati
    raise ValueError(f"manca la chiusura del {fine}")


def _chiusa_in_anticipo(t: Tesi) -> date | None:
    """Giorno in cui una tesi attiva è stata chiusa o invalidata prima della data di verifica (B-007)."""
    if t.stato not in (Stato.chiusa, Stato.invalidata) or not t.data_verifica:
        return None
    for voce in reversed(t.diario):
        if _CAMBIO_IN_ANTICIPO.match(voce.nota or "") and voce.data < t.data_verifica:
            return voce.data
    return None


_CAMBIO_IN_ANTICIPO = re.compile(r"Stato: (bozza|attiva|in_revisione|osservazione) -> (chiusa|invalidata)\b")
_APPROVATA = re.compile(r"Stato: \w+ -> (attiva|in_revisione)\b")


def _approvata(t: Tesi) -> bool:
    """PM l'ha approvata: è stata attiva o in revisione, oggi o in passato."""
    return t.stato in (Stato.attiva, Stato.in_revisione) or any(_APPROVATA.match(v.nota or "") for v in t.diario)


def stop_toccato(t: Tesi, prezzi: dict[date, float], fino: date) -> date | None:
    """Prima chiusura oltre lo stop dopo l'apertura (sotto per le long, sopra per le short). Scelta del PM 20/12:
    come in un trade vero, la tesi è persa da quel giorno. Le neutrali hanno già la fascia nella condizione."""
    stop = t.livelli.stop_tesi
    if stop is None or t.direzione.value not in ("long", "short"):
        return None
    oltre = operator.lt if t.direzione.value == "long" else operator.gt
    return next((g for g in sorted(prezzi) if t.aperta_il < g <= fino and oltre(prezzi[g], stop)), None)


def _valuta(t: Tesi, prezzi: dict[date, float], attesa: str | None = None,
            netto: float = 1.0) -> tuple[date, int]:
    """Restituisce la seduta decisiva e l'esito, oppure il motivo del rinvio. `prezzi` sono già nei termini
    dell'apertura (B-185); `attesa` è un evento societario senza fattore; `netto` il fattore degli eventi già
    compresi nella soglia."""
    fine = t.data_verifica
    if not fine or fine <= t.aperta_il:
        raise ValueError("verifica da fissare dopo l'apertura")
    u = t.uscita_listino
    if u and t.aperta_il < u.data < fine:
        # B-238: dopo il ritiro dal listino non ci sono chiusure; il corrispettivo incassato vale come ultima chiusura
        prezzi = {g: v for g, v in prezzi.items() if g < u.data} | {u.data: float(u.prezzo)}
        fine = u.data
    if t.probabilita is None:
        raise ValueError("manca la probabilità")
    if not any(s.strip() for s in t.invalidazione):
        raise ValueError("manca l'invalidazione")
    stop = stop_toccato(t, prezzi, fine)
    letta = interpreta(t.condizione_successo, t.data_verifica)
    if not letta:
        raise ValueError("condizione di successo non interpretabile")
    op, soglia, entro = letta
    if op.endswith("_media"):
        # Regola del PM del 20/12, per tutte le tesi: una chiusura oltre lo stop la chiude persa, anche quando la
        # condizione dice di valutarla alla data. Il rapporto tra chiusura e media non cambia con gli eventi
        # societari (stesso fattore su entrambi).
        if stop:
            return stop, 0
        if attesa:
            raise ValueError(attesa)
        seduta = _seduta_di_verifica(t, fine, prezzi)
        media = media_alla_seduta(prezzi, seduta, int(soglia))
        return seduta, int(_OPERATORI[op.split("_")[0]](prezzi[seduta], media))
    if netto != 1.0:  # soglia scritta nei termini dopo l'evento: si riporta a quelli dell'apertura
        soglia = (soglia[0] / netto, soglia[1] / netto) if op == "tra" else soglia / netto
    if stop and not entro:
        return stop, 0
    if attesa and not entro:
        raise ValueError(attesa)
    if op == "tra":
        seduta = _seduta_di_verifica(t, fine, prezzi)
        basso, alto = soglia
        return seduta, int(basso <= prezzi[seduta] <= alto)
    if not math.isfinite(soglia):
        raise ValueError("soglia non valida")
    confronto = _OPERATORI[op]
    if not entro:
        seduta = _seduta_di_verifica(t, fine, prezzi)
        return seduta, int(confronto(prezzi[seduta], soglia))

    # Un superamento osservato basta per confermare l'evento. Per escluderlo
    # occorre copertura dell'intera finestra, anche se il valore finale è noto.
    sedute = sorted(g for g in prezzi if t.aperta_il < g <= fine)
    for giorno in sedute:
        if stop and giorno >= stop:
            return stop, 0  # lo stop è arrivato prima dell'evento
        if confronto(prezzi[giorno], soglia):
            return giorno, 1
    if stop:
        return stop, 0
    if attesa:
        raise ValueError(attesa)
    giorno = t.aperta_il + timedelta(days=1)
    while giorno <= fine:
        if (giorno.weekday() < 5 or t.ticker in _CRYPTO) and giorno not in prezzi:
            raise ValueError(f"serie incompleta dal {giorno}")
        giorno += timedelta(days=1)
    if not sedute:
        raise ValueError("nessuna chiusura nel periodo")
    return sedute[-1], 0


def contro_consenso(esiti: list[dict]) -> str:
    """Desk contro Wall Street: per le tesi con i due obiettivi, chi è andato più vicino al prezzo alla verifica."""
    righe = [e for e in esiti if e.get("obiettivo_desk") and e.get("obiettivo_consenso")]
    if not righe:
        return ""
    desk = sum(abs(e["prezzo"] - e["obiettivo_desk"]) < abs(e["prezzo"] - e["obiettivo_consenso"]) for e in righe)
    pari = sum(abs(e["prezzo"] - e["obiettivo_desk"]) == abs(e["prezzo"] - e["obiettivo_consenso"]) for e in righe)
    r = ["", "## Desk contro consenso", "",
         f"Su {len(righe)} tesi con l'obiettivo medio degli analisti, il desk è andato più vicino al prezzo finale "
         f"{desk} volte, il consenso {len(righe) - desk - pari}" + (f", pari {pari}" if pari else "") + ".", "",
         "| Tesi | Riferimento | Obiettivo desk | Obiettivo consenso | Prezzo alla verifica | Più vicino |",
         "|---|---|---|---|---|---|"]
    for e in sorted(righe, key=lambda x: x["id_tesi"]):
        vicino = "desk" if abs(e["prezzo"] - e["obiettivo_desk"]) < abs(e["prezzo"] - e["obiettivo_consenso"]) \
            else ("pari" if abs(e["prezzo"] - e["obiettivo_desk"]) == abs(e["prezzo"] - e["obiettivo_consenso"])
                  else "consenso")
        r.append(f"| {e['id_tesi']} | {e.get('prezzo_riferimento') or '–'} | {e['obiettivo_desk']} | "
                 f"{e['obiettivo_consenso']} | {e['prezzo']} | {vicino} |")
    return "\n".join(r) + "\n"


def _pagella(oggi: date, esiti: list[dict], attese: dict[str, str]) -> str:
    righe = [f"# Pagella del {oggi}", "",
             "Dall'inizio del registro. Hit rate = quota di condizioni avverate. "
             "Brier = media di (probabilità − esito)², migliore se vicino a zero.", ""]
    if not esiti:
        righe.append("Nessuna previsione valutata.")
    else:
        righe.extend(["| Gruppo | Tesi | Hit rate | Brier |", "|---|---:|---:|---:|"])
        gruppi = defaultdict(list)
        for e in esiti:
            gruppi["Totale"].append(e)
            for chiave, nome in (("autore", "Autore"), ("asset_class", "Asset class"), ("regime", "Regime")):
                gruppi[f"{nome} · {e.get(chiave) or 'n.d.'}"].append(e)
            if "approvata" in e:  # le righe prima del 13/12 non lo dicono
                gruppi["Approvate dal PM" if e["approvata"] else "Solo proposte del desk"].append(e)
        for gruppo, campione in gruppi.items():
            hit = mean(r["esito"] for r in campione)
            brier = mean(r["brier"] for r in campione)
            righe.append(f"| {gruppo} | {len(campione)} | {hit:.1%} | {brier:.4f} |")
        righe.extend(["", "## Verifiche di oggi", ""])
        nuovi = [e for e in esiti if e["valutata_il"] == oggi.isoformat()]
        if not nuovi:
            righe.append("Nessuna nuova verifica.")
        for e in nuovi:
            esito = "sì" if e["esito"] else "no"
            righe.append(f"- {e['id_tesi']} · {e['condizione_successo']} · {esito} "
                         f"({e['prezzo']} il {e['data_prezzo']}, Brier {e['brier']:.4f})")
    if attese:
        righe.extend(["", "## Verifiche rinviate", ""])
        righe.extend(f"- {id_tesi} — {motivo}" for id_tesi, motivo in attese.items())
    return "\n".join(righe) + "\n"


def _eseguiti(file: Path, oggi: date) -> list[dict] | None:
    """Usa solo informazioni già disponibili nella giornata italiana della pagella."""
    if not file.exists():
        return None
    noti = {}
    for linea in file.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        r = json.loads(linea)
        giorno = date.fromisoformat(r["data"])
        if giorno > oggi:
            continue
        if r.get("registrato_il"):
            arrivo = datetime.fromisoformat(r["registrato_il"])
            if arrivo.tzinfo is None:
                raise ValueError("Manca il fuso orario della registrazione dell'eseguito")
            if arrivo.astimezone(ZoneInfo("Europe/Rome")).date() > oggi:
                continue
        lato = r["lato"].strip().lower()
        if lato not in {"acquisto", "vendita"}:
            raise ValueError("Lato sconosciuto nel registro degli eseguiti")
        # Il testo del messaggio e gli importi restano nel registro originale.
        voce = {"id": r["id"], "ticker": r["ticker"].strip().upper(),
                "lato": lato, "data": giorno.isoformat()}
        if noti.setdefault(r["id"], voce) != voce:
            raise ValueError("ID con dati discordanti nel registro degli eseguiti")
    return sorted(noti.values(), key=lambda r: (r["data"], r["id"])) if noti else None


def _decisioni(tesi: list[Tesi], esiti: dict[str, dict], oggi: date,
               eseguiti: list[dict] | None) -> list[dict]:
    """Vista ricalcolabile delle proposte del desk. Non usa le posizioni di oggi."""
    from .ombra import _proposta_del_desk

    per_titolo = defaultdict(list)
    righe = []
    for t in sorted(tesi, key=lambda t: t.id):
        if t.aperta_il > oggi or not _proposta_del_desk(t):
            continue
        e = esiti.get(t.id, {})
        # Una chiusura anticipata ferma la ricerca di eseguiti, non la previsione.
        fine = min(d for d in (oggi, t.data_verifica, _chiusa_in_anticipo(t),
                               date.fromisoformat(e["data_prezzo"]) if e else None) if d)
        riga = {
            "id_tesi": t.id, "ticker": t.ticker, "direzione": t.direzione.value,
            "autore": e.get("autore", t.autore.strip()), "aperta_il": t.aperta_il.isoformat(),
            "data_verifica": t.data_verifica.isoformat() if t.data_verifica else None,
            "condizione_successo": e.get("condizione_successo", t.condizione_successo),
            "probabilita": e.get("probabilita", t.probabilita), "fine_finestra": fine.isoformat(),
            "scelta": "senza_eseguito" if eseguiti else "registro_assente",
            "eseguiti": [], "esito": e.get("esito"), "brier": e.get("brier"),
            "valutata_il": e.get("valutata_il"), "data_prezzo": e.get("data_prezzo"),
        }
        if t.direzione.value == "neutrale":
            riga["scelta"] = "neutrale"
        else:
            lato = "acquisto" if t.direzione.value == "long" else "vendita"
            per_titolo[t.ticker, lato].append(riga)
        righe.append(riga)

    for movimento in eseguiti or []:
        giorno = movimento["data"]
        candidati = [r for r in per_titolo[movimento["ticker"], movimento["lato"]]
                     if r["aperta_il"] <= giorno <= r["fine_finestra"]]
        for r in candidati:
            # La data da sola non stabilisce l'ordine tra proposta ed eseguito nello stesso giorno.
            if len(candidati) > 1 or giorno == r["aperta_il"]:
                if not r["eseguiti"]:
                    r["scelta"] = "ambigua"
            else:
                r["scelta"] = "seguita"
                r["eseguiti"].append(movimento)
    return righe


def _riflessione(decisioni: list[dict]) -> str:
    """Descrive gli scarti osservati. Le cause di mercato richiedono un riesame."""
    righe = ["", "## Cosa abbiamo sbagliato e perché", ""]
    if not decisioni:
        return "\n".join([*righe, "Nessuna proposta del desk registrata.", ""])
    chiuse = [r for r in decisioni if r["esito"] is not None]
    righe.append(f"Proposte del desk verificate · {len(chiuse)} su {len(decisioni)}. "
                 "Il confronto riguarda la previsione, indipendentemente dal risultato economico.")
    if any(r["scelta"] == "registro_assente" for r in decisioni):
        righe.append("Registro degli eseguiti assente o vuoto alla data. Confronto tra scelte non disponibile.")
    else:
        righe.extend(["", "Una proposta seguita ha un eseguito compatibile per data, titolo e lato. "
                      "Una vendita può anche ridurre una posizione lunga. "
                      "L'assenza di un eseguito non dimostra un rifiuto.", ""])
        for stato, nome in (("seguita", "Seguite"), ("senza_eseguito", "Senza eseguito"),
                            ("ambigua", "Attribuzione ambigua"), ("neutrale", "Neutrali")):
            gruppo = [r for r in chiuse if r["scelta"] == stato]
            n = len(gruppo)
            if not n and stato in ("ambigua", "neutrale"):
                continue
            sintesi = f"- {nome} · {n} {'verificata' if n == 1 else 'verificate'}"
            if n:
                successi = sum(r["esito"] for r in gruppo)
                sintesi += f", condizioni avverate {successi}/{n}"
                if n >= 5:
                    sintesi += f", Brier medio {mean(r['brier'] for r in gruppo):.4f}"
            righe.append(sintesi)

    autori = defaultdict(list)
    for r in chiuse:
        autori[r["autore"]].append(r)
    righe.extend(["", "### Errori ricorrenti per autore", ""])
    if not autori:
        righe.append("Nessuna previsione del desk ancora valutata.")
    for autore, campione in sorted(autori.items()):
        if len(campione) < 5:
            righe.append(f"- {autore} · campione insufficiente ({len(campione)} su 5 verifiche).")
            continue
        ricorrenze = []
        for segno, nome, esito in ((operator.gt, "sopra", 0), (operator.lt, "sotto", 1)):
            fascia = [r for r in campione if segno(r["probabilita"], 0.5)]
            errori = [r for r in fascia if r["esito"] == esito]
            if len(errori) >= 2:
                esempi = ", ".join(r["id_tesi"] for r in errori[:2])
                fatto = "avvenuto" if esito else "mancato"
                previsione = mean(r["probabilita"] for r in fascia)
                frequenza = mean(r["esito"] for r in fascia)
                ricorrenze.append(f"probabilità {nome} il 50%, evento {fatto} in "
                                  f"{len(errori)} casi su {len(fascia)} ({esempi}). "
                                  f"Probabilità media {previsione:.0%}, frequenza osservata {frequenza:.0%}")
        testo = ". ".join(ricorrenze) or "nessun errore di questo tipo ripetuto"
        righe.append(f"- {autore} · {testo}.")
    if any(len(gruppo) >= 5 for gruppo in autori.values()):
        righe.append("\nGli scarti indicano quali ipotesi rivedere. Per attribuire una causa "
                     "occorre rileggere i dossier. Le stime al 50% sono escluse dal confronto direzionale.")
    return "\n".join(righe) + "\n"


def aggiorna(config: Config, oggi: date | None = None) -> Path:
    """Aggiunge una sola riga per tesi, poi ne registra la chiusura nel diario."""
    oggi = oggi or date.today()
    registro = Registro(config.cartella_tesi)
    ledger = config.radice / "ledger" / "punteggi.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    esiti = {}
    if ledger.exists():
        for riga in ledger.read_text(encoding="utf-8").splitlines():
            e = json.loads(riga)
            if e["id_tesi"] in esiti:
                raise ValueError(f"Esito duplicato per {e['id_tesi']}")
            esiti[e["id_tesi"]] = e

    # Anche le tesi chiuse o invalidate prima della data restano valutate alla loro data (B-007): l'esito non
    # dipende dal momento in cui si è usciti.
    # Scelta del PM 13/12: anche le bozze con probabilità entrano in pagella (misurano il desk, non solo le idee
    # approvate); nella classifica restano separate.
    aperte = (Stato.bozza, Stato.attiva, Stato.in_revisione, Stato.osservazione)
    tutte = registro.tutte()
    eseguiti = _eseguiti(ledger.with_name("eseguiti.jsonl"), oggi)
    if len({t.id for t in tutte}) != len(tutte):
        raise ValueError("ID duplicati fra le proposte del registro")
    scadute = [t for t in tutte if t.data_verifica and t.data_verifica <= oggi and (
        (t.stato in aperte and (t.stato != Stato.bozza or t.probabilita is not None))
        or (_chiusa_in_anticipo(t) and t.id not in esiti))]
    # Le tesi non ancora scadute entrano solo se lo stop è già stato toccato. Vale anche per quelle già chiuse o
    # invalidate, se lo stop è arrivato entro il giorno della chiusura: l'esito è certo e non aspetta la data (B-321).
    in_corso = [t for t in tutte if t not in scadute and t.id not in esiti
                and (t.stato in aperte or _chiusa_in_anticipo(t))
                and t.probabilita is not None and t.data_verifica and t.data_verifica > oggi
                and t.livelli.stop_tesi is not None]
    prezzi, regimi = _storico(config.cartella_dati, oggi, {t.ticker for t in scadute + in_corso})
    eventi = eventi_societari.carica(config.radice / "config" / "eventi_societari.yaml")  # B-185

    def rettificata(t: Tesi):
        return eventi_societari.rettifica(prezzi[t.ticker], eventi.get(t.ticker, []), t.aperta_il)

    scadute += [t for t in in_corso if stop_toccato(t, rettificata(t)[0], min(_chiusa_in_anticipo(t) or oggi, oggi))]
    for t in scadute:
        if Path(t.id).name != t.id or not registro.esiste(t.id) or registro.carica(t.id) != t:
            raise ValueError(f"File e ID della tesi non corrispondono: {t.id}")
    attese = {}
    with ledger.open("a", encoding="utf-8") as file:
        for t in scadute:
            # Una ripartenza dopo la scrittura nel ledger completa solo il diario.
            if t.id not in esiti:
                serie, _, attesa = rettificata(t)
                netto = eventi_societari.nette(eventi.get(t.ticker, []), t.id, t.aperta_il,
                                               t.data_verifica or oggi)
                try:
                    seduta, esito = _valuta(t, serie, attesa, netto)
                except ValueError as exc:
                    attese[t.id] = str(exc)
                    continue
                p_giudicata = t.probabilita_iniziale if t.probabilita_iniziale is not None else t.probabilita
                esiti[t.id] = {
                    "id_tesi": t.id, "ticker": t.ticker, "autore": (t.autore or "").strip() or t.fonte,
                    "asset_class": (t.asset_class or "").strip() or "n.d.", "fonte": t.fonte,
                    "regime": regimi.get(t.aperta_il, "n.d."),
                    "aperta_il": t.aperta_il.isoformat(), "data_verifica": t.data_verifica.isoformat(),
                    "condizione_successo": t.condizione_successo, "probabilita": p_giudicata,
                    "esito": esito, "brier": (p_giudicata - esito) ** 2,
                    "prezzo": prezzi[t.ticker][seduta], "data_prezzo": seduta.isoformat(),
                    "valutata_il": oggi.isoformat(),
                }
                f_seduta = eventi_societari.rettifica(prezzi[t.ticker], eventi.get(t.ticker, []), t.aperta_il,
                                                      seduta)[1]
                if f_seduta != 1.0:
                    esiti[t.id]["fattore_eventi"] = round(f_seduta, 6)
                esiti[t.id]["approvata"] = _approvata(t)
                obiettivo_desk = t.livelli.obiettivo_iniziale or t.livelli.obiettivo  # mai l'obiettivo corretto dopo
                if t.obiettivo_consenso and obiettivo_desk:  # controllo del bias del 20/12
                    esiti[t.id] |= {"obiettivo_desk": obiettivo_desk, "obiettivo_consenso": t.obiettivo_consenso,
                                    "prezzo_riferimento": t.prezzo_riferimento}
                for campo in ("probabilita_codice", "probabilita_gjr", "probabilita_caso"):  # B-081; caso = «resta com'è»
                    if getattr(t, campo) is not None:
                        esiti[t.id][campo] = getattr(t, campo)
                if stop_toccato(t, serie, seduta) == seduta and esito == 0:
                    esiti[t.id]["stop"] = True
                if anticipo := _chiusa_in_anticipo(t):
                    esiti[t.id]["chiusa_in_anticipo"] = anticipo.isoformat()
                file.write(json.dumps(esiti[t.id], ensure_ascii=False, allow_nan=False) + "\n")
                file.flush()
            e = esiti[t.id]
            motivo = f"Verifica del {e['data_prezzo']} a {e['prezzo']}, esito {e['esito']}"
            if e.get("stop"):
                motivo = f"Stop toccato il {e['data_prezzo']} a {e['prezzo']}: tesi persa (esito 0)"
            if t.stato in aperte:
                registro.cambia_stato(t.id, Stato.chiusa, motivo, giorno=oggi)
            else:  # già chiusa: si annota l'esito senza cambiare lo stato
                tesi = registro.carica(t.id)
                quando = "subito, lo stop era già toccato" if tesi.data_verifica > oggi else "alla data"
                tesi.diario.append(VoceDiario(data=oggi, nota=f"Previsione valutata {quando}. {motivo}"))
                registro.salva(tesi)

    pagella = config.cartella_dati / "pagella" / f"{oggi}.md"
    pagella.parent.mkdir(parents=True, exist_ok=True)
    visibili = {k: e for k, e in esiti.items() if date.fromisoformat(e["valutata_il"]) <= oggi}
    decisioni = _decisioni(tutte, visibili, oggi, eseguiti)
    ledger.with_name("decisioni.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n" for r in decisioni), encoding="utf-8")
    from .calibrazione import calibra, in_markdown as calibrazione_md

    from . import postmortem  # B-109

    valutate = {t.id: registro.carica(t.id) for t in tutte if t.id in visibili}
    prezzi_pm, _ = _storico(config.cartella_dati, oggi, {t.ticker for t in valutate.values()})
    schede = postmortem.scrivi(config.radice, valutate, visibili, prezzi_pm, oggi)
    pagella.write_text(_pagella(oggi, list(visibili.values()), attese) + "\n" + calibrazione_md(
        calibra(list(visibili.values()))) + postmortem.in_markdown(schede) + contro_consenso(
        list(visibili.values())) + _riflessione(decisioni),
        encoding="utf-8")
    return pagella
