"""Motore dati del mattino nel repo pubblico `desk-calcolo` (21/12/2026).

Le Actions di questo repo sono ferme dal 20/12 (minuti privati finiti). I sensori che usano solo dati di mercato
pubblici girano nel repo pubblico, ogni mattina prima del brief, e il desk privato li riporta qui:

- `giro(config)` (repo pubblico, `desk mattino-pubblico`): sensori macro FRED, banche centrali, apertura macro,
  agente FX, materie prime, analista materie, revisioni delle stime (B-077) e calendario dei conti a 90 giorni sui simboli di
  `config/simboli_mercato.txt` (lo stesso elenco alfabetico delle chiusure: niente quantità né pesi); dal 22/12 anche
  ampiezza dell'S&P 500 e sensori crypto, fermi al 18/12 quando giravano nelle Actions private. Scrive le
  solite cartelle di `dati/` e l'indice `dati/mattino/indice.json` con i file da riportare.
- `importa(config)` (repo privato, `desk mattino-importa`): scarica dal raw di GitHub i file dell'indice nelle stesse
  cartelle di `dati/`, poi rimette le parti personali che nel pubblico non ci sono: l'effetto dei cambi sul book
  (dal pacchetto `dati/ultimo.json`) e le etichette book/tesi del calendario. Riprende anche i file datati dei giorni
  saltati dal privato (`giorni_saltati`, B-322).

Nel pubblico non c'è il book: il controllo delle parole di `strumenti/calcolo_pubblico.py` lo garantisce.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from .config import Config

URL_BASE = "https://raw.githubusercontent.com/Sbirrondi/desk-calcolo/main/"
INDICE = "dati/mattino/indice.json"
CARTELLE = ("macro", "banche_centrali", "fx", "materie_prime", "materie", "calendario", "aste", "stime", "cuscinetto",
            "ampiezza", "crypto", "flussi_etf", "geopolitica", "depositi", "attese", "fondamentali")
GIORNI_CONTI = 90
GIORNI_RECUPERO = 14  # quanto indietro si cercano i giorni saltati
DATATO = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def _passi() -> list[tuple[str, Callable[[Config], object]]]:
    """Nell'ordine giusto: l'apertura macro legge le banche centrali, FX e materie leggono l'apertura."""
    def macro(c):
        from .macro_sensori import raccogli
        return raccogli(c)

    def banche(c):
        from .banche_centrali import raccogli
        return raccogli(c)

    def apertura(c):
        from .agente_macro import raccogli
        return raccogli(c)

    def fx(c):
        from .agente_fx import raccogli
        return raccogli(c)

    def materie_prime(c):
        from .materie_prime import esegui
        return esegui(c)

    def materie(c):
        from .agente_materie import raccogli
        return raccogli(c)

    def aste(c):
        from .aste_treasury import raccogli
        return raccogli(c)

    def stime(c):
        from .stime import raccogli
        return raccogli(c)

    def cuscinetto(c):
        from .cuscinetto import raccogli
        return raccogli(c)

    def ampiezza(c):  # 22/12: ferma al 18/12 con le Actions private, qui solo dati di mercato pubblici
        from .ampiezza import raccogli
        return raccogli(c)

    def crypto(c):
        from .crypto_sensori import raccogli
        return raccogli(c)

    def flussi_etf(c):
        from .flussi_etf import raccogli
        return raccogli(c)

    def geopolitica(c):  # 23/12: indice GPR settimanale (il container non raggiunge il sito)
        from .geopolitica import raccogli
        return raccogli(c)

    def depositi(c):  # 23/12: la SEC rifiuta le Actions pubbliche, il feed RSS dei depositi no
        from .depositi import raccogli
        return raccogli(c)

    def attese(c):  # 23/12: regole da seguire in simulato alla prossima occasione (lista nelle crisi)
        from .attese_regole import raccogli
        return raccogli(c)

    def fondamentali(c):  # 24/12 (B-265): nome, settore e multipli per le schede Società, ferme al 18/12
        from .fondamentali import raccogli
        return raccogli(c)

    def bilanci(c):  # 24/12 (B-266): prospetti di ricambio per l'Hub, i più vecchi per primi
        from .bilanci import raccogli
        return raccogli(c)

    return [("macro", macro), ("banche centrali", banche), ("apertura macro", apertura), ("fx", fx),
            ("materie prime", materie_prime), ("materie", materie), ("aste treasury", aste), ("stime", stime),
            ("cuscinetto", cuscinetto), ("ampiezza", ampiezza), ("crypto", crypto), ("flussi etf", flussi_etf),
            ("geopolitica", geopolitica), ("depositi", depositi),
            ("attese", attese), ("fondamentali", fondamentali), ("bilanci", bilanci)]


def calendario(config: Config, simboli: list[str], oggi: date | None = None, giorni: int = GIORNI_CONTI,
               trimestrali: Callable[[list[str]], dict] | None = None,
               http: Callable[[str], bytes] | None = None) -> dict:
    """Come `desk calendario`, ma sui simboli pubblici e a `giorni` giorni; etichette book/tesi spente."""
    from . import sentiment as se

    oggi = oggi or date.today()
    esito: dict = {"data": oggi.isoformat(), "trimestrali": [], "macro": [], "errori": {}, "giorni": giorni,
                   "fonte": "repo pubblico, simboli di config/simboli_mercato.txt"}
    try:
        esito["trimestrali"] = se.date_trimestrali((trimestrali or se.scarica_trimestrali)(simboli), oggi, giorni)
        for r in esito["trimestrali"]:
            r["nel_book"], r["con_tesi"] = False, False
    except Exception as e:  # noqa: BLE001
        esito["errori"]["trimestrali"] = f"{type(e).__name__}: {e}"[:300]
    try:
        esito["macro"] = se.leggi_macro(json.loads((http or se._http)(se.FOREXFACTORY)), oggi, se.parametri(config))
    except Exception as e:  # noqa: BLE001
        esito["errori"]["macro"] = f"{type(e).__name__}: {e}"[:300]
    cartella = config.cartella_dati / "calendario"
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / f"{oggi.isoformat()}.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1, default=str),
                                                       encoding="utf-8")
    (cartella / "ultimo.md").write_text(se.calendario_md(esito), encoding="utf-8")
    return esito


def indice(cartella_dati: Path, oggi: date, errori: dict[str, str] | None = None) -> dict:
    """File da riportare nel privato: per ogni cartella gli `ultimo.*`/`apertura.*` e il JSON datato più recente."""
    file = []
    for nome in CARTELLE:
        d = cartella_dati / nome
        if not d.is_dir():
            continue
        fissi = sorted(f for f in d.iterdir() if f.is_file() and f.stem in {"ultimo", "apertura"}
                       and f.suffix in {".md", ".json"})
        datati = sorted(f for f in d.iterdir() if f.is_file() and DATATO.match(f.name))
        for f in fissi + datati[-1:]:
            file.append(f"dati/{nome}/{f.name}")
    return {"data": oggi.isoformat(), "file": file, "errori": errori or {}}


def giro(config: Config, oggi: date | None = None, simboli: list[str] | None = None,
         passi: list[tuple[str, Callable[[Config], object]]] | None = None, **calendario_kw) -> dict:
    """Tutti i passi, ognuno con il suo errore: un sensore che cade non ferma gli altri."""
    from .mercato_pubblico import FILE_SIMBOLI, leggi_simboli

    oggi = oggi or date.today()
    errori: dict[str, str] = {}
    for nome, passo in (passi if passi is not None else _passi()):
        try:
            passo(config)
        except Exception as e:  # noqa: BLE001
            errori[nome] = f"{type(e).__name__}: {e}"[:300]
    try:
        elenco = simboli if simboli is not None else leggi_simboli(config.radice / FILE_SIMBOLI)
        cal = calendario(config, [s for s in elenco if not s.startswith("^") and "=" not in s], oggi,
                         **calendario_kw)
        errori.update({f"calendario {k}": v for k, v in cal["errori"].items()})
    except Exception as e:  # noqa: BLE001
        errori["calendario"] = f"{type(e).__name__}: {e}"[:300]
    esito = indice(config.cartella_dati, oggi, errori)
    f = config.radice / INDICE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    return esito


# ---------------------------------------------------------------- ritorno nel privato

def _http(url: str) -> bytes:  # pragma: no cover - rete
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _sicuro(rel: str) -> bool:
    parti = Path(rel).parts
    return (len(parti) == 3 and parti[0] == "dati" and parti[1] in CARTELLE and ".." not in parti
            and re.fullmatch(r"[\w.\-]+\.(md|json)", parti[2]) is not None)


def _riprova(esito: dict, rifai) -> bool:
    """Rifà la prova del caso con quello che il privato sa in più (carry col broker, pagella); True se cambia."""
    idee = esito.get("idee") or []
    prima = json.dumps([(i.get("prova_caso"), i.get("stato")) for i in idee], sort_keys=True)
    rifai(idee)
    return json.dumps([(i.get("prova_caso"), i.get("stato")) for i in idee], sort_keys=True) != prima


def rifinisci(config: Config) -> list[str]:
    """Rimette le parti personali: cambi sul book e etichette book/tesi del calendario."""
    fatti = []
    d = config.cartella_dati
    try:
        book = json.loads((d / "ultimo.json").read_text(encoding="utf-8")).get("book")
    except (OSError, ValueError):
        book = None
    fx_file = d / "fx" / "ultimo.json"
    eurusd = None
    try:  # la pagella delle idee macro dà i punti di storia alla prova del caso (regola g)
        pagella = json.loads((d / "pagella" / "idee_macro.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pagella = None
    if fx_file.is_file():
        from . import agente_fx as fx
        from .conto_ue import arricchisci

        esito = json.loads(fx_file.read_text(encoding="utf-8"))
        p = fx.parametri(config)
        cambiato = False
        eurusd = ((esito.get("coppie") or {}).get("USD") or {}).get("valore")
        if book:
            esito["book"] = fx.impatto_book(book, esito.get("coppie") or {}, p)
            cambiato = True
            fatti.append("cambi sul book")
        if fx.aggiungi_taglia(esito, p.get("perdita_max_idea_eur")):  # la taglia resta nel privato
            cambiato = True
            fatti.append("taglia delle idee FX")
        nuove = [i for i in esito.get("idee") or [] if "ue" not in i]
        if p.get("conto_ue") and nuove:  # il conto e la sua dimensione restano nel privato
            arricchisci(nuove, p["conto_ue"], p["perdita_max_idea_eur"], eurusd, esito.get("coppie"),
                        p["orizzonte_giorni"])
            cambiato = True
            fatti.append("idee FX sul conto UE")
        if _riprova(esito, lambda lista: fx.prova_caso(lista, p, pagella)):
            cambiato = True
            fatti.append("prova del caso sulle idee FX")
        from .costi_fx import segna_limiti, tabella_future
        if "future_rischio" not in esito and esito.get("coppie"):
            esito["future_rischio"] = tabella_future(esito["coppie"], p.get("costi_fx"))
        if segna_limiti(esito, (p.get("costi_fx") or {}).get("soglie_rischio_eur") or [], p.get("perdita_max_idea_eur")):
            cambiato = True  # soglie e tetto restano nel privato
            fatti.append("rischio di un solo micro future")
        if cambiato:
            testo = json.dumps(esito, ensure_ascii=False, indent=1)
            fx_file.write_text(testo, encoding="utf-8")
            if esito.get("data"):
                (d / "fx" / f"{esito['data']}.json").write_text(testo, encoding="utf-8")
            (d / "fx" / "ultimo.md").write_text(fx.in_markdown(esito), encoding="utf-8")
    mt_file = d / "materie" / "ultimo.json"
    if mt_file.is_file():
        from . import agente_fx as fx
        from . import agente_materie as mt
        from .conto_ue import arricchisci

        esito = json.loads(mt_file.read_text(encoding="utf-8"))
        p = mt.parametri(config)
        cambiato = False
        if fx.aggiungi_taglia(esito, p.get("perdita_max_idea_eur")):
            cambiato = True
            fatti.append("taglia delle idee materie")
        nuove = [i for i in esito.get("idee") or [] if "ue" not in i]
        if p.get("conto_ue") and nuove:
            arricchisci(nuove, p["conto_ue"], p["perdita_max_idea_eur"], eurusd or p["conto_ue"].get("eurusd"),
                        None, p["orizzonte_giorni"])
            cambiato = True
            fatti.append("idee materie sul conto UE")
        if _riprova(esito, lambda lista: mt.prova_caso(lista, p, pagella)):
            cambiato = True
            fatti.append("prova del caso sulle idee materie")
        if cambiato:
            testo = json.dumps(esito, ensure_ascii=False, indent=1)
            mt_file.write_text(testo, encoding="utf-8")
            if esito.get("data"):
                (d / "materie" / f"{esito['data']}.json").write_text(testo, encoding="utf-8")
            (d / "materie" / "ultimo.md").write_text(mt.in_markdown(esito), encoding="utf-8")
    gp_file = d / "geopolitica" / "ultimo.json"
    if gp_file.is_file():  # legame con le premesse delle idee aperte, che sono private
        from . import geopolitica as gp

        esito = json.loads(gp_file.read_text(encoding="utf-8"))
        try:
            reg = json.loads((d / "paper" / "registro.json").read_text(encoding="utf-8"))
            attive = {k for k, v in reg.items() if v.get("stato") == "attiva"}
        except (OSError, ValueError, AttributeError):
            attive = set()
        gp.collega(esito, (config.dati.get("geopolitica") or {}).get("idee") or {}, attive)
        gp_file.write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "geopolitica" / "ultimo.md").write_text(gp.in_markdown(esito), encoding="utf-8")
        fatti.append("premesse geopolitiche delle idee")
    cal = sorted((d / "calendario").glob("????-??-??.json")) if (d / "calendario").is_dir() else []
    if cal:
        from . import sentiment as se
        from .alternativi import universo

        esito = json.loads(cal[-1].read_text(encoding="utf-8"))
        u = universo(config)
        for r in esito.get("trimestrali") or []:
            r["nel_book"], r["con_tesi"] = r.get("ticker") in u["book"], r.get("ticker") in u["tesi"]
        cal[-1].write_text(json.dumps(esito, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (d / "calendario" / "ultimo.md").write_text(se.calendario_md(esito), encoding="utf-8")
        fatti.append("etichette del calendario")
    if (d / "stime" / "ultimo.json").is_file():
        from . import stime
        from .alternativi import universo

        stime.etichetta(config, universo(config))
        fatti.append("etichette delle stime")
    return fatti


def giorni_saltati(config: Config, ind: dict, base: str, http: Callable[[str], bytes]) -> tuple[dict, dict[str, str]]:
    """Dopo un fermo del privato riprende i JSON datati che il pubblico ha tenuto (B-322).

    Per ogni cartella con un file datato nell'indice cerca i giorni mancanti fra il primo presente negli ultimi
    `GIORNI_RECUPERO` giorni e quello dell'indice. Non tocca i file già scritti né gli `ultimo.*`; i file ripresi
    portano `recuperato_il`, perché quel giorno il desk non li ha guardati. Le fotografie delle tesi
    (`dati/istantanee/`) non si ricostruiscono. Restituisce ({"ripresi": {giorno: [cartelle]}, "persi": [giorni]}, errori):
    «perso» è un giorno che il pubblico non ha in nessuna cartella."""
    ripresi: dict[str, list[str]] = {}
    cercati: set[str] = set()
    errori: dict[str, str] = {}
    for rel in ind.get("file") or []:
        if not _sicuro(rel) or not DATATO.match(Path(rel).name):
            continue
        cartella, fine = Path(rel).parts[1], date.fromisoformat(Path(rel).stem)
        presenti = {f.stem for f in (config.radice / rel).parent.glob("????-??-??.json")}
        inizio = (fine - timedelta(days=GIORNI_RECUPERO)).isoformat()
        prima = [g for g in presenti if inizio <= g < fine.isoformat()]
        if not prima:  # cartella nuova: non c'è un archivio da completare
            continue
        g = date.fromisoformat(min(prima)) + timedelta(days=1)
        while g < fine:
            nome = g.isoformat()
            if nome not in presenti:
                cercati.add(nome)
                try:
                    dati = json.loads(http(f"{base}dati/{cartella}/{nome}.json").decode("utf-8"))
                    if isinstance(dati, dict):
                        dati["recuperato_il"] = date.today().isoformat()
                    (config.radice / rel).with_name(f"{nome}.json").write_text(
                        json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
                    ripresi.setdefault(nome, []).append(cartella)
                except urllib.error.HTTPError as e:
                    if e.code != 404:  # 404: il pubblico quel giorno non l'ha scritto
                        errori[f"{cartella} del {nome}"] = f"HTTP {e.code}"
                except Exception as e:  # noqa: BLE001 - si ritenta domattina
                    errori[f"{cartella} del {nome}"] = f"{type(e).__name__}: {e}"[:300]
            g += timedelta(days=1)
    dubbi = {k[-10:] for k in errori}
    return {"ripresi": dict(sorted(ripresi.items())), "persi": sorted(cercati - set(ripresi) - dubbi)}, errori


def saltati_md(saltati: dict) -> str:
    """Una riga su cosa è tornato e cosa è perso; i fine settimana senza dati si dicono solo quando qualcosa è tornato."""
    def giorno(g: str) -> str:
        return f"{date.fromisoformat(g):%d/%m}"

    ripresi = saltati.get("ripresi") or {}
    persi = [g for g in saltati.get("persi") or [] if ripresi or date.fromisoformat(g).weekday() < 5]
    parti = []
    if ripresi:
        parti.append("tornati " + ", ".join(f"{giorno(g)} ({len(c)} cartell{'a' if len(c) == 1 else 'e'})"
                                             for g, c in ripresi.items()))
    if persi:
        parti.append("assenti anche nel pubblico " + ", ".join(map(giorno, persi)))
    return f"Giorni saltati: {'; '.join(parti)}" if parti else ""


def importa(config: Config, base: str = URL_BASE, http: Callable[[str], bytes] = _http) -> dict:
    ind = json.loads(http(base + INDICE).decode("utf-8"))
    scritti, saltati = [], []
    for rel in ind.get("file") or []:
        if not _sicuro(rel):
            saltati.append(rel)
            continue
        dest = config.radice / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(http(base + rel))
        scritti.append(rel)
    saltati_giorni, cadute_giorni = giorni_saltati(config, ind, base, http)
    rifiniti, errori = rifinisci(config), dict(ind.get("errori") or {}) | cadute_giorni
    try:
        chiusure = json.loads(http(base + "dati/mercato/chiusure.json").decode("utf-8"))
    except Exception as e:  # noqa: BLE001 - restano le fonti di ieri, con la loro data
        chiusure, errori["chiusure pubbliche"] = None, f"{type(e).__name__}: {e}"[:300]
    try:  # B-266: fuori dall'indice, perché si scaricano solo i titoli con i conti cambiati
        from . import bilanci
        nuovi = bilanci.importa(config, base, http)
        if nuovi:
            rifiniti.append(f"bilanci di {len(nuovi)} società")
    except Exception as e:  # noqa: BLE001 - restano i conti già riportati
        errori["bilanci"] = f"{type(e).__name__}: {e}"[:300]
    if "dati/fondamentali/ultimo.json" in scritti:  # B-302: dopo i bilanci e prima delle schede, che copiano il flusso
        try:
            from . import flusso_cassa  # solo nel privato
            rifiniti.append(f"flusso di cassa dai conti di {len(flusso_cassa.scrivi(config.cartella_dati))} società")
        except Exception as e:  # noqa: BLE001 - l'Hub non mostra la stima di Yahoo al posto dei conti
            errori["flusso di cassa"] = f"{type(e).__name__}: {e}"[:300]
    if "dati/fondamentali/ultimo.json" in scritti:  # B-287: prima delle schede, che copiano la data
        try:
            from . import calendario_conti  # solo nel privato
            file = sorted((config.cartella_dati / "calendario").glob("????-??-??.json"))
            cal = json.loads(file[-1].read_text(encoding="utf-8")) if file else {}
            passate = calendario_conti.correggi_profili(config.cartella_dati, cal, date.today())
            if passate:
                rifiniti.append(f"data dei prossimi conti di {len(passate)} società")
        except Exception as e:  # noqa: BLE001 - restano le date di Yahoo
            errori["date dei conti"] = f"{type(e).__name__}: {e}"[:300]
    if chiusure and "dati/fondamentali/ultimo.json" in scritti:  # B-272: prima delle schede, che copiano i multipli
        try:
            from . import adr, multipli_valuta  # solo nel privato, come le schede
            corretti = multipli_valuta.correggi_file(config.cartella_dati, chiusure, adr.leggi(config.radice))
            if corretti:
                rifiniti.append(f"multipli di {len(corretti)} società (altra valuta o valore d'impresa impossibile)")
            stime = multipli_valuta.valute_stime(config.cartella_dati, chiusure)
            if stime:
                rifiniti.append(f"valuta dell'utile atteso di {len(stime)} società")
        except Exception as e:  # noqa: BLE001 - restano i multipli di Yahoo
            errori["multipli in altra valuta"] = f"{type(e).__name__}: {e}"[:300]
    if chiusure and "dati/fondamentali/ultimo.json" in scritti:  # B-265: schede delle società con una tesi, che sono private
        try:
            from . import societa
            fatte = societa.dal_pubblico(config, chiusure)
            rifiniti.append(f"schede di {len(fatte)} società")
        except Exception as e:  # noqa: BLE001 - il brief va avanti con le schede di ieri
            errori["schede delle società"] = f"{type(e).__name__}: {e}"[:300]
    try:  # B-288: dopo i bilanci, che dicono da dove viene l'utile
        from . import utile_ricorrente  # solo nel privato
        gonfiati = utile_ricorrente.scrivi(config.cartella_dati)
        if gonfiati:
            rifiniti.append(f"P/E con utili fuori dalla gestione: {len(gonfiati)} società")
    except Exception as e:  # noqa: BLE001 - i profili restano come sono
        errori["utili fuori dalla gestione"] = f"{type(e).__name__}: {e}"[:300]
    from . import sensori_pubblici  # B-270: prima di `rifai`, che legge le quote Polymarket di oggi
    riportate, cadute = sensori_pubblici.importa(config, base, http)
    rifiniti += riportate
    errori |= cadute
    if chiusure:  # B-269: mappa, mosse e allerte giravano solo nelle Actions private
        from . import fonti_ferme  # nel repo pubblico il modulo non c'è: lì `importa` non si usa
        rifatte, cadute = fonti_ferme.rifai(config, chiusure)
        rifiniti += rifatte
        errori |= cadute
    from .indice_corse import importa as importa_corse

    corse = importa_corse(config.radice, base, http)  # B-166: esito di ogni workflow pubblico per l'Hub
    return {"data": ind.get("data"), "scritti": scritti, "saltati": saltati, "errori": errori,
            "rifiniti": rifiniti, "corse": len(corse["corse"]), "giorni_saltati": saltati_giorni}
