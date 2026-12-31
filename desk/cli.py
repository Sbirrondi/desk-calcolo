"""Riga di comando del desk: `desk --help`.

Il motore Python fa solo lavoro meccanico e gratuito (dati, controlli, registro).
L'analisi la scrive l'analista dentro Claude, seguendo le procedure in agenti/.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

import yaml
from datetime import date
from pathlib import Path

from .config import carica_config
from .tesi import Direzione, Registro, Stato, Tesi, controlla, crea_id


def _cmd_hub(args, config) -> int:
    if args.comando == "cot":
        from .cot import esegui
    else:
        from .ottimizzatore import esegui
    esegui(config, oggi=date.fromisoformat(args.oggi) if args.oggi else date.today())
    print(f"Dati aggiornati in dati/{args.comando}/")
    return 0


def _cmd_ampiezza(args, config) -> int:
    from .ampiezza import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)))
    return 0


def _cmd_sintesi_sensori(args, config) -> int:
    from .sintesi_sensori import in_markdown, raccogli, scrivi

    if args.prova:
        print(in_markdown(raccogli(config)))
    else:
        print(f"Sintesi dei sensori in {scrivi(config)}")
    return 0


def _cmd_trimestrali(args, config) -> int:
    from .trimestrali import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)))
    return 0


def _cmd_dati(args, config) -> int:
    from .pacchetto import genera, salva

    p = genera(config)
    percorso = salva(p, config)
    mancanti = [t for t, q in p.quotazioni.items() if q.prezzo is None]
    print(f"Pacchetto dati salvato in {percorso} ({len(p.allarmi)} allarmi sulle tesi)")
    if mancanti:
        print(f"Quotazioni non disponibili: {', '.join(mancanti)}")
    return 0


def _cmd_chiusure_pubbliche(args, config) -> int:
    from .mercato_pubblico import leggi_simboli, scarica, scrivi

    from .mercato_pubblico import FILE_BARRE, conserva, separa_barre

    dati, barre = separa_barre(scarica(leggi_simboli(Path(args.simboli))))
    prima = [json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {} for f in (Path(args.uscita), Path(args.uscita).parent / FILE_BARRE.name)]
    if rimesse := conserva(dati, barre, *prima):
        print(f"Sedute perse da Yahoo e riprese dal file di prima ({len(rimesse)}): {', '.join(rimesse[:20])}")
    scrivi(dati, Path(args.uscita))
    scrivi(barre, Path(args.uscita).parent / FILE_BARRE.name)
    falliti = [t for t, s in dati["simboli"].items() if not s.get("chiusure")]
    print(f"Chiusure salvate in {args.uscita}: {dati['simboli_ok']}/{dati['simboli_totali']} simboli")
    if falliti:
        print(f"Senza dati: {', '.join(falliti)}")
    from datetime import datetime, timezone

    from .mercato_pubblico import vecchi

    v = vecchi(dati, datetime.now(timezone.utc).date())
    if v["vecchi"]:
        print(f"Fermi a prima dell'ultima seduta ({len(v['vecchi'])}): {', '.join(v['vecchi'][:30])}")
    if v["bloccante"]:
        print("✗ Chiusure vecchie: il giro non è riuscito (salvato lo stesso, il desk legge la data di ogni chiusura).")
        return 3
    return 0 if dati["simboli_ok"] else 1


def _cmd_mattino_pubblico(args, config) -> int:
    from .mattino_pubblico import giro

    esito = giro(config)
    print(f"Mattino pubblico: {len(esito['file'])} file nell'indice")
    for k, v in esito["errori"].items():
        print(f"  {k}: {v}")
    return 0 if esito["file"] else 1


def _cmd_importi_bloccati(args, config) -> int:
    """Controllo sui dati veri: quali testi del desk il filtro degli importi del book ferma oggi, e dove."""
    from .piattaforma import bloccati, fonti_dell_hub, importi_del_book

    importi = importi_del_book(config)
    trovati = [(n, b) for n, d in fonti_dell_hub(config).items() for b in bloccati(d, importi)]
    if not trovati:
        print("✓ nessun testo del desk coincide con un importo del book: le pagine dell'hub si aprono")
        return 0
    print(f"✗ {len(trovati)} testi toccati dal filtro degli importi (nell'Hub il numero esce coperto, «•••», o la pagina non si apre):")
    for n, b in trovati:
        print(f"  - {n} {b['percorso']}: «{b['testo']}»")
    print("Un numero in questi testi coincide (all'euro o al centesimo) con un importo del book di oggi. Se è un prezzo,"
          " scrivilo come soglia del titolo («Chiusura di TICKER sotto X €»); altrimenti toglilo.")
    return 1


def _cmd_freno_mensile(args, config) -> int:
    import json

    from . import freno_mensile as fm

    d = fm.da_file(config, args.mese or fm.mese_di(date.today()))
    fm.salva(config, d)
    print(json.dumps(d, ensure_ascii=False, indent=1) if args.json else fm.testo(d), end="" if not args.json else "\n")
    return 0


def _cmd_piano_paper(args, config) -> int:
    import json

    from . import catena_mattino as cm
    from . import piano_paper as pp

    radice = Path(config.radice)
    leggi = cm.lettore_locale(Path(args.radice)) if args.radice else cm.lettore_rete()
    uscita = radice / pp.USCITA
    oggi = date.fromisoformat(args.oggi) if args.oggi else date.today()
    esiti = []
    for nome in args.piano or [str(pp.FILE)]:
        piano = pp.carica(radice / nome)
        f = uscita / f"{piano['id']}.json"
        prima = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
        e = pp.esegui(piano, leggi, oggi, prima, radice)
        pp.salva(e, uscita)
        esiti.append(e)
    if args.json:
        print(json.dumps(esiti[0] if len(esiti) == 1 else esiti, ensure_ascii=False, indent=1, default=str))
    else:
        print("\n\n".join(pp.testo(e) for e in esiti))
        if len(esiti) > 1:
            print("\n" + pp.confronto(esiti))
            regola = ((yaml.safe_load((radice / "config" / "desk.yaml").read_text(encoding="utf-8")) or {})
                      .get("piano_paper") or {}).get("regola_marzo")
            if regola:
                sc = pp.scelta(esiti, regola)
                print(f"\nRegola di marzo (misura al {regola['misura_al']}, scritta prima del 4/1): oggi direbbe "
                      f"{sc['consigliata']}, perché {sc['perche']}."
                      + (f" Solo confronto: {', '.join(sc['solo_confronto'])}." if sc["solo_confronto"] else "")
                      + "".join(f" Esclusa {k}: {', '.join(m)}." for k, m in sc["escluse"].items()))
    return 0


def _cmd_sconto_holding(args, config) -> int:
    from . import sconto_holding as sh

    try:
        print(sh.in_markdown(sh.raccogli(config)), end="")
    except (OSError, ValueError) as e:
        print(f"Sconto delle holding non calcolato: {e}", file=sys.stderr)
        return 1
    return 0


def _cmd_condizioni(args, config) -> int:
    """Registro unico delle condizioni di ritorno (config/condizioni.yaml): controllo sulle chiusure pubbliche."""
    from . import condizioni as cz

    elenco = cz.carica(config.radice / "config" / "condizioni.yaml")
    if args.valida:
        print(f"Registro valido: {len(elenco)} condizioni.")
        return 0
    from .mercato_pubblico import FontePubblica

    tickers = [p["ticker"] for c in elenco for p in c["prove"]]
    storici = cz.storici_pubblici(FontePubblica().dati, tickers)
    oggi = date.fromisoformat(args.oggi) if args.oggi else date.today()
    esito = cz.esegui(config.radice, storici, oggi)
    righe = cz.righe_brief(esito)
    print("\n".join(righe) if righe else f"Nessuna condizione scattata o vicina ({esito['conteggi']}).")
    return 0


def _cmd_pagella_letture(args, config) -> int:
    """Pagella delle letture macro e cambi: giudicate contro «resta tutto com'è», le altre in attesa."""
    from . import pagella_letture
    from .tesi import Registro

    def _scarica(url):
        import urllib.request
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.read().decode()
    eventi = pagella_letture.carica_eventi(config.radice, _scarica)
    d = pagella_letture.esegui(config.radice, Registro(config.radice / "tesi").tutte(), date.today(), eventi)
    print(pagella_letture.in_markdown(d))
    return 0


def _cmd_adr(args, config) -> int:
    from datetime import date

    from . import adr
    from .mercato_pubblico import FontePubblica
    from .multipli_valuta import cambio
    from .tesi import Registro

    try:
        chiusure = FontePubblica().dati
        if not args.ticker:
            d = adr.raccogli(config, chiusure, date.today(), Registro(config.cartella_tesi).aperte())
            testo = adr.riga(d) if args.riga else adr.in_markdown(d).rstrip()
        else:
            t = args.ticker.upper()
            coppia, voce = adr.valute(config.radice).get(t), adr.leggi(config.radice).get(t)
            if not coppia:
                raise ValueError(f"{t}: nei fondamentali del mattino prezzo e conti sono nella stessa valuta, o il titolo manca")
            if not voce and args.azioni is None:
                raise ValueError(f"{t} non è in {adr.FILE.as_posix()}: aggiungilo o usa --azioni (azioni ordinarie per titolo)")
            voce = {**(voce or {}), **({"azioni": args.azioni} if args.azioni else {})}
            fx = args.cambio or cambio(*coppia, chiusure)
            if not fx:
                raise ValueError(f"manca il cambio {coppia[0]}/{coppia[1]}: usa --cambio")
            testo = adr.conto(t, voce, fx, coppia, args.utile, args.cambio_base, args.multiplo).rstrip()
    except (OSError, ValueError) as e:
        print(f"Effetto del cambio non calcolato: {e}", file=sys.stderr)
        return 1
    if testo:
        print(testo)
    return 0


def _cmd_tesorerie(args, config) -> int:
    from datetime import date

    from . import tesorerie as te

    try:
        if args.moneta is not None:
            if not args.ticker or args.prezzo is None:
                raise ValueError("con --moneta servono il titolo e --prezzo")
            v = next((x for x in te.leggi(config.radice) if x["ticker"] == args.ticker.upper()), None)
            if not v:
                raise ValueError(f"{args.ticker} non è in {te.FILE.as_posix()}")
            d = {"data": date.today().isoformat(), "tesorerie": [te.valuta(v, args.prezzo, args.moneta, date.today())]}
        else:
            d = te.raccogli(config)
    except (OSError, ValueError) as e:
        print(f"Tesorerie in cripto non calcolate: {e}", file=sys.stderr)
        return 1
    testo = te.riga(d) if args.riga else te.in_markdown(d).rstrip()
    if testo:
        print(testo)
    return 0


def _cmd_rimborsi(args, config) -> int:
    from . import rimborsi

    try:
        print(rimborsi.in_markdown(rimborsi.raccogli(config)), end="")
    except (OSError, ValueError) as e:
        print(f"Rimborsi delle convertibili non calcolati: {e}", file=sys.stderr)
        return 1
    return 0


def _cmd_ingressi(args, config) -> int:
    from . import ingressi

    try:
        print(ingressi.in_markdown(ingressi.raccogli(config)), end="")
    except OSError as e:
        print(f"Lista d'attesa non controllata, chiusure pubbliche non raggiungibili: {e}", file=sys.stderr)
        return 1
    return 0


def _cmd_filone(args, config) -> int:
    """B-205: segnali e registro del filone revisioni (lunedì), esiti alla 63ª seduta."""
    import json

    from . import filoni
    from .mercato_pubblico import FontePubblica

    if args.azione == "valuta":
        print(filoni.testo_valuta(filoni.valuta(config.radice, FontePubblica().dati), filoni.carica(config.radice)["regola"]), end="")
        return 0
    f = config.cartella_dati / "stime" / "ultimo.json"
    if not f.is_file():
        print("Mancano le stime: prima `desk mattino-importa`.", file=sys.stderr)
        return 1
    dati = json.loads(f.read_text(encoding="utf-8"))
    if not args.registra:
        regola = filoni.carica(config.radice)["regola"]
        print(filoni.testo_registro({"fermo": f"sola lettura, stime del {dati.get('data')}", "registrate": [], "saltate": {},
                                     "segnali": filoni.segnali(dati.get("righe") or [], regola)}), end="")
        return 0
    esito = filoni.registra(config.radice, dati, FontePubblica().dati)
    print(filoni.testo_registro(esito), end="")
    return 1 if esito["fermo"] else 0


def _cmd_previsioni_data(args, config) -> int:
    """B-290: fissa le probabilità nuove delle previsioni a data e dice a che punto è il confronto con la regola."""
    from . import previsioni_data

    nuove = previsioni_data.fissa(config.radice)
    d = previsioni_data.costruisci(config.radice, date.today())
    if not d:
        print("Nessuna previsione a data nei registri.")
        return 1
    print((f"Fissate {nuove} previsioni nuove.\n" if nuove else "") + previsioni_data.testo(d), end="")
    return 1 if d["da_scrivere"] or d["errori"] else 0


def _cmd_date_fda(args, config) -> int:
    from . import date_fda, previsioni_data

    r = date_fda.aggiorna(config, date.today())
    previsioni_data.fissa(config.radice)  # le previsioni nuove su banche e macro si fissano con le altre
    print(date_fda.testo(r), end="")
    return 1 if r["senza_esito"] else 0


def _cmd_decisioni_strategie(args, config) -> int:
    from . import storico_decisioni as sd

    adesso, oggi = sd.correnti(config), date.today()
    nuovi = [x for x in sd.cambi(config.radice, adesso, oggi) if x["giorno"] == oggi.isoformat()]
    f = sd.salva(config.radice, adesso, oggi)
    print(f"Decisioni salvate in {f.relative_to(config.radice)}" if f else "Nessuna decisione cambiata dall'ultima foto.")
    for x in nuovi:
        print(f"- {x['nome']}: {x['testo']}" + (f" ({x['motivo']})" if x["motivo"] else ""))
    return 0


def _cmd_catena_mattino(args, config) -> int:
    import json

    from . import catena_mattino as cm

    leggi = cm.lettore_locale(Path(args.radice)) if args.radice else cm.lettore_rete()
    esito = cm.controlla(leggi, date.fromisoformat(args.oggi) if args.oggi else date.today())
    if args.json:
        print(json.dumps(esito, ensure_ascii=False, indent=1))
    elif args.riga:
        print(cm.riga(esito))
    else:
        print(cm.testo(esito))
    return 0


def _cmd_quota_actions(args, config) -> int:
    import json

    from . import quota_actions as qa

    oggi = date.fromisoformat(args.oggi) if args.oggi else date.today()
    try:
        rip = qa.esegui(config, oggi)
    except Exception as e:  # gh assente o GitHub che non risponde: il brief va avanti
        print(f"Quota Actions non letta: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rip, ensure_ascii=False, indent=1))
    elif args.riga:
        print(qa.riga(rip, qa.parametri(config)))
    else:
        print(qa.testo(rip))
    return 0


def _cmd_catene_opzioni(args, config) -> int:
    from .sensori_pubblici import raccogli_catene

    e = raccogli_catene(config)
    misure = f" ({e['titoli']} titoli su {e['su']}, put quotate {e['quota_quotate']:.0%})" if "titoli" in e else ""
    print(("Catene di opzioni salvate" if e["scritto"] else f"Resta il file di prima: {e['motivo']}") + misure)
    return 1 if e.get("guasto") else 0


def _cmd_sensori_pubblici(args, config) -> int:
    from .sensori_pubblici import raccogli

    e = raccogli(config)
    print(f"Sensori del {e['data']}: {len(e['opzioni'])} catene di opzioni ({e['senza_catena']} titoli senza), "
          f"{len(e['polymarket'])} mercati Polymarket")
    for k, v in e["errori"].items():
        print(f"  errore, {k}: {v}")
    return 0 if e["opzioni"] or e["polymarket"] else 1


def _cmd_mattino_importa(args, config) -> int:
    from datetime import date

    from . import catalizzatori
    from .mattino_pubblico import importa, saltati_md

    esito = importa(config)
    if esito["scritti"]:
        try:
            catalizzatori.esegui(config, date.today())
        except Exception as e:  # noqa: BLE001 - i file del mattino sono già scritti, il brief va avanti
            print(f"Catalizzatori non aggiornati: {type(e).__name__}")
    from .hub_portafogli import aggiorna as portafogli_hub

    print(portafogli_hub(config))
    from .pesi_storici import aggiorna as pesi_cambio

    print(pesi_cambio(config))
    print(f"Mattino del {esito['data']} dal repo pubblico: {len(esito['scritti'])} file; "
          f"rifiniti: {', '.join(esito['rifiniti']) or 'niente'}")
    if riga := saltati_md(esito.get("giorni_saltati") or {}):
        print(riga)
    for k, v in esito["errori"].items():
        print(f"  errore nel pubblico, {k}: {v}")
    from . import mercato_pubblico as mp

    try:  # ogni mattina: un'idea nuova con un titolo fuori dall'elenco pubblico resta senza misura
        if avviso := mp.avviso_mancanti(mp.mancanti(config, mp.elenco_in_rete())):
            print(avviso)
    except Exception as e:  # noqa: BLE001 - un avviso in meno non ferma il brief
        print(f"Elenco pubblico dei simboli non controllato: {type(e).__name__}")
    return 0 if esito["scritti"] else 1


def _cmd_indice_corsa(args, config) -> int:
    from .indice_corse import file_cambiati, registra

    file = list(args.file or [])
    if args.da_git:
        file += file_cambiati(config.radice)
    c = registra(config.radice, args.flusso, args.esito, file=file)
    print(f"Corsa {c['flusso']} del {c['quando_utc']}: {c['esito']}, {len(c['file'])} file")
    return 0


def _cmd_cruscotto(args, config) -> int:
    from .cruscotto import genera

    print(f"Cruscotto salvato in {genera(config, cockpit=args.cockpit)}")
    return 0


def _cmd_portafoglio(args, config) -> int:
    from .portafoglio import testo, ultimo

    print(testo(ultimo(config), dettagli=True))
    return 0


def _cmd_hub_portafogli(args, config) -> int:
    from .hub_portafogli import genera

    print(f"Portafogli dell'Hub scritti in {genera(config)}")
    from .pesi_storici import aggiorna as pesi_cambio

    print(pesi_cambio(config))
    return 0


def _cmd_decadimento(args, config) -> int:
    """B-188: congela le soglie di decadimento delle promosse che non le hanno ancora (le altre non si toccano)."""
    from hub.backend import desk_api
    from hub.backend.strategie_api import catalogo

    from .decadimento import congela, costruisci

    c = catalogo(desk_api.pacchetto(), config.radice, robustezza=False)["strategie"]
    nuove = congela(config.radice, c, date.today())
    print(f"Soglie scritte ora: {', '.join(nuove) if nuove else 'nessuna (già tutte congelate)'}")
    for r in costruisci(config.radice, c)["strategie"]:
        print(f"  {r['stato']:<10} {r['nome']}")
    return 0


def _cmd_hub_storia(args, config) -> int:
    from .hub_storia import esegui

    e = esegui(config)
    print(f"Storia per l'Hub: {e['tickers']} titoli, {e['scritti']} file aggiornati, {len(e['errori'])} senza dati")
    for t, err in sorted(e["errori"].items()):
        print(f"  {t}: {err}")
    return 0


def _cmd_ombra(args, config) -> int:
    from .ombra import gemello, testo

    print(testo(gemello(config)))
    return 0


def _cmd_eseguiti(args, config) -> int:
    import json

    from .eseguiti import registra

    record = json.loads(Path(args.json).read_text(encoding="utf-8"))
    fatti, scarti = registra(config, record if isinstance(record, list) else [record])
    print(f"Registrati {len(fatti)}: " + ", ".join(f"{f['lato']} {f['ticker']} {f['quantita']:g} a {f['prezzo']:g}"
                                                  for f in fatti))
    print(f"Scartati {len(scarti)}" + "".join(f"\n- {m}" for m in scarti))
    return 0


def _cmd_revisore_numeri(args, config) -> int:
    from .revisore_numeri import controlla, in_markdown

    testo = Path(args.brief).read_text(encoding="utf-8")
    fonti = (config.dati.get("revisore_numeri", {}) or {}).get("fonti", [])
    esito = controlla(testo, config.radice, fonti)
    print(in_markdown(esito), end="")
    return 1 if args.severo and esito["senza_fonte"] else 0


def _cmd_dossier_controlla(args, config) -> int:
    from .controllo_dossier import controlla_file, resoconto, tesi_attive

    voci = []
    if args.attive:
        for t, d in tesi_attive(config.radice / "tesi"):
            voci.append((f"{d} · {t.get('id')}", str(t.get("autore", "")), controlla_file(d, tesi=t)))
    for f in args.file:
        voci.append((f, "", controlla_file(Path(f))))
    if not voci:
        print("Serve un dossier (percorso) oppure --attive.")
        return 2
    print(resoconto(voci, solo_gravi=args.gravi))
    gravi = any(a.grave for _, autore, av in voci for a in av if autore != "biro")
    return 1 if args.rigida and gravi else 0


def _cmd_sec_correnti(args, config) -> int:
    from .sec_correnti import aggiorna, http_sec

    print(f"Depositi nuovi: {aggiorna(config.radice, http_sec)}")
    return 0


def _cmd_pagella_macro(args, config) -> int:
    from .pagella_macro import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_decisioni(args, config) -> int:
    from datetime import date

    from .decisioni import carica, in_markdown, pagella
    from .punteggi import _storico

    oggi = date.today()
    dec = carica(config.radice / "decisioni")
    simboli = {str(d.get("ticker")).upper() for d in dec if d.get("ticker")}
    prezzi, _ = _storico(config.cartella_dati, oggi, simboli) if simboli else ({}, {})
    testo = in_markdown(pagella(dec, prezzi, oggi))
    if not args.prova:
        uscita = config.cartella_dati / "pagella" / "decisioni.md"
        uscita.parent.mkdir(parents=True, exist_ok=True)
        uscita.write_text(testo, encoding="utf-8")
    print(testo, end="")
    return 0


def _cmd_tassi_scomposti(args, config) -> int:
    from .tassi_scomposti import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)["scomposizione"]), end="")
    return 0


def _cmd_cftc_mercati(args, config) -> int:
    from .cftc_mercati import aggiorna_pubblico, http_cftc, in_markdown, raccogli

    if args.pubblica:
        print(f"Calcolo CFTC salvato: {aggiorna_pubblico(http_cftc, config.radice)}")
        return 0
    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_mappa_mercati(args, config) -> int:
    from .mappa_mercati import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_mosse_macro(args, config) -> int:
    from .mosse_macro import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_reazione_eventi(args, config) -> int:
    from .reazione_eventi import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_scenari(args, config) -> int:
    from .scenari_trimestre import esegui, in_markdown

    print(in_markdown(esegui(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_short_interest(args, config) -> int:
    if args.pubblica:
        from .finra_pubblico import aggiorna, http_finra
        print(f"File FINRA salvato: {aggiorna(http_finra, radice=config.radice)}")
        return 0
    from .short_interest import in_markdown, raccogli
    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_volume_short(args, config) -> int:
    from datetime import date as _d

    from .volume_short import aggiorna, http_finra
    dal = _d.fromisoformat(args.dal)
    al = _d.fromisoformat(args.al) if args.al else _d.today()
    n = aggiorna(http_finra, dal, al, radice=config.radice, massimo=args.massimo, paralleli=args.paralleli)
    print(f"Volume short FINRA: {n} giorni nuovi in archivio")
    return 0


def _cmd_depositi(args, config) -> int:
    from .avvisi_depositi import esegui, in_markdown

    print(in_markdown(esegui(config)), end="")
    return 0


def _cmd_sveglia_sec(args, config) -> int:
    from .sveglia_sec import dal_pubblico, in_markdown, sveglia

    nuove = dal_pubblico(config) if args.dal_pubblico else sveglia(config)
    print(in_markdown(nuove), end="")
    return 0


def _cmd_veglia(args, config) -> int:
    from .veglia import soglie, sorvegliati, veglia

    if args.soglie:
        for t, s in soglie(config, sorvegliati(config)[2]).items():
            def n(x):
                return f"{x:.2f}".replace(".", ",")
            sigma = f"sigma {n(s['sigma_pct'])}% a {s['sedute']} sedute" if s["sigma_pct"] else "senza storia"
            print(f"{t}: soglia {n(s['soglia_pct'])}% ({sigma})")
        return 0
    nuove, elenco = veglia(config, args.momento)
    print(f"Veglia ({args.momento}): {len(elenco)} titoli sorvegliati, {len(nuove)} allerte nuove.")
    for e in nuove:
        print(f"- [{e['tipo']}] {e['messaggio']}")
    return 0


def _cmd_sveglie(args, config) -> int:
    from .sveglie import riga, sveglie

    nuove, errori = sveglie(config, args.momento)
    print(f"Sveglie dei sensori ({args.momento}): {len(nuove)} allerte nuove.")
    for e in nuove:
        print(riga(e))
    for fonte, testo in errori.items():
        print(f"Fonte non disponibile: {fonte}: {testo}")
    return 0


def _cmd_storico_sensori(args, config) -> int:
    if args.vendite:
        from .vendite_insider import esegui as vendite

        print(vendite(config))
        return 0
    from .storico_sensori import esegui

    print(esegui(config))
    return 0


def _cmd_paracadute(args, config) -> int:  # pragma: no cover - scarica da Yahoo, gira nelle Actions
    from .paracadute import esegui

    print(esegui(config, soglia=args.soglia / 100), end="")
    return 0


def _cmd_istantanea(args, config) -> int:
    from .istantanea import da_calendario, dopo, pre

    oggi = date.today()
    if args.fase == "dopo":
        for c in dopo(config, oggi):
            print(f"Reazione misurata in {c / 'dopo.md'}")
        return 0
    tickers = [t.strip().upper() for t in (args.ticker or "").split(",") if t.strip()] or \
        (da_calendario(config, oggi) if args.auto else [])
    if not tickers:
        print("Nessun conto di book o tesi oggi.")
    for t in tickers:
        print(f"Istantanea in {pre(config, t, oggi) / 'pre.md'}")
    return 0


def _cmd_banche_centrali(args, config) -> int:
    from .banche_centrali import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)))
    return 0


def _cmd_alternativi(args, config) -> int:
    from .alternativi import raccogli

    sensori = [x.strip() for x in args.solo.split(",")] if args.solo else ["insider", "opzioni", "polymarket"]
    esito = raccogli(config, sensori=sensori, scrivi=not args.prova)
    print(f"Sensori alternativi: {len(esito['universo_usa'])} titoli USA, {len(esito['insider'])} transazioni "
          f"insider, {len(esito['opzioni'])} catene di opzioni, {len(esito['polymarket'])} mercati Polymarket, "
          f"{len(esito['segnali'])} segnali.")
    for s in esito["segnali"]:
        fonte = f" [{s['emittente']}: {', '.join(s['depositi'][:2])}]" if s.get("depositi") else ""
        print(f"- {s['messaggio']}{fonte}")
    for fonte, errore in esito["errori"].items():
        print(f"! {fonte}: {errore}")
    return 0


def _cmd_sentiment(args, config) -> int:
    from .sentiment import raccogli

    sensori = [x.strip() for x in args.solo.split(",")] if args.solo else ["notizie", "reddit", "stocktwits"]
    e = raccogli(config, sensori=sensori, scrivi=not args.prova)
    print(f"Notizie e sentiment: {len(e['notizie'])} titoli con notizie, {len(e['reddit'])} su Reddit, "
          f"{len(e['stocktwits'])} su StockTwits, {len(e['segnali'])} segnali.")
    for s in e["segnali"]:
        print(f"- {s['messaggio']}")
    for fonte, errore in e["errori"].items():
        print(f"! {fonte}: {errore}")
    return 0


def _cmd_voci(args, config) -> int:
    from .voci import FONTI, aggiorna_pagella, giro_md, raccogli

    if args.pagella:
        print(aggiorna_pagella(config).read_text(encoding="utf-8"))
        return 0
    fonti = [x.strip() for x in args.solo.split(",")] if args.solo else list(FONTI)
    print(giro_md(raccogli(config, fonti=fonti, scrivi=not args.prova)))
    return 0


def _cmd_calendario(args, config) -> int:
    from .sentiment import calendario, calendario_md

    print(calendario_md(calendario(config, scrivi=not args.prova)))
    return 0


def _cmd_conti_date(args, config) -> int:
    import json
    from datetime import date

    from .calendario_conti import (conti_nei_trade, date_da_confermare, date_delle_tesi, date_md, date_tesi_md, impostazioni,
                                   note_dei_trade, piani)
    from .tesi import Registro

    file = sorted((config.radice / "dati" / "calendario").glob("????-??-??.json"))
    cal = json.loads(file[-1].read_text(encoding="utf-8")) if file else {}
    p = impostazioni(config)
    pp, oggi, alias = piani(config.radice), date.today(), p.get("alias")
    righe = date_da_confermare(pp, cal, oggi, alias, int(p["piano_giorni"]))
    print(date_md(righe, file[-1].stem if file else "(manca)"))
    # B-287: le stesse date dentro le tesi e i trade su carta
    tesi = date_delle_tesi([t.model_dump(mode="json") for t in Registro(config.cartella_tesi).tutte()], pp, cal, oggi, alias)
    try:
        trade = json.loads((config.cartella_dati / "paper" / "trade.json").read_text(encoding="utf-8")).get("strategie") or []
    except (OSError, ValueError):
        trade = []
    note = note_dei_trade(config.radice, trade)
    print(date_tesi_md(tesi, conti_nei_trade(trade, note, pp, cal, oggi, alias)), end="")
    return 0


def _cmd_utili_gonfiati(args, config) -> int:
    from . import utile_ricorrente as ur

    ur.scrivi(config.cartella_dati)
    print(ur.in_markdown(ur.leggi(config.cartella_dati)), end="")
    return 0


def _cmd_date_spostate(args, config) -> int:
    from datetime import date

    from . import date_spostate as ds
    from .calendario_conti import piani

    foto = ds.leggi(config.radice / "dati" / "calendario", date.today(), args.giorni)
    ultima = foto[max(foto)] if foto else {}
    con_tesi = {str(e.get("ticker", "")).upper() for e in ultima.get("trimestrali") or [] if e.get("con_tesi")}
    print(ds.in_markdown(ds.spostate(foto, piani(config.radice)), sorted(foto), con_tesi), end="")
    return 0


def _cmd_settimane(args, config) -> int:
    from datetime import date

    from . import settimane

    print(settimane.in_markdown(settimane.carica(config.radice / "config" / "esercizi_settimane.yaml"), date.today(), args.ticker), end="")
    return 0


def _cmd_storico_guide(args, config) -> int:
    from datetime import date

    from . import storico_guide as sg

    voci = sg.carica(config.radice / "config" / "storico_guide.yaml")
    print(sg.in_markdown(voci, args.ticker), end="")
    if not args.ticker:
        mancano = sg.da_fare(sg.conti_dei_piani(config.radice / "agenti" / "conti"), voci, date.today())
        print(f"\nPiani con un numero sulla guida e nessuno storico: {len(mancano)}. "
              + ", ".join(f"{t} {d.day}/{d.month}" for d, t in mancano[:20]) + (", …" if len(mancano) > 20 else ""))
    return 0


def _cmd_pagella_sensori(args, config) -> int:
    from .pagella_sensori import aggiorna

    percorso = aggiorna(config)
    print(percorso.read_text(encoding="utf-8"))
    return 0


def _cmd_apertura_macro(args, config) -> int:
    from .agente_macro import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_materie(args, config) -> int:
    from .agente_materie import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_fx(args, config) -> int:
    from .agente_fx import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_macro(args, config) -> int:
    from .macro_sensori import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)))
    return 0


def _cmd_diluizione(args, config) -> int:
    from .diluizione import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_ftd(args, config) -> int:
    from .ftd import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_tredici_f(args, config) -> int:
    from .tredici_f import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_cassa(args, config) -> int:
    from .cassa import esegui

    print(esegui(config, args.ticker, scarica=args.scarica), end="")
    return 0


def _cmd_livelli(args, config) -> int:
    import json
    from datetime import date as _date

    from . import backtest as bt
    from .livelli import esamina, in_markdown, indice_coppia

    nome, extra = args.ticker, {}
    if args.coppia:  # B-286: livelli sull'indice della coppia, come nei blocchi ```paper```
        if args.csv or args.prezzo is not None:
            print("Con --coppia i livelli sono sull'indice (100 = ultima chiusura): niente --prezzo, e --csv-dir al "
                  "posto di --csv.", file=sys.stderr)
            return 2
        cartella = Path(args.csv_dir) if args.csv_dir else None
        gambe = [bt.storico_csv(cartella / f"{t}.csv") if cartella else bt.storico_yahoo(t)
                 for t in (args.ticker, args.coppia)]
        c, nome, extra = indice_coppia(*gambe, args.beta), f"{args.ticker}/{args.coppia}", {"togli_rumore": True}
        fonte = (f"indice della coppia (100 = ultima chiusura, beta {args.beta:g}) da "
                 f"{'CSV' if cartella else 'Yahoo Finance, chiusure giornaliere rettificate'}; i costi per lato sono sul "
                 "lordo, quindi coprono le quattro operazioni; il prestito dello short non è compreso")
    elif args.csv or args.csv_dir:
        args.csv = args.csv or str(Path(args.csv_dir) / f"{args.ticker}.csv")
        c, fonte = bt.storico_csv(Path(args.csv)), f"CSV {Path(args.csv).name}"
    else:  # pragma: no cover - rete
        c, fonte = bt.storico_yahoo(args.ticker), "Yahoo Finance, chiusure giornaliere rettificate"
    e = esamina(c, nome, stop=args.stop, obiettivo=args.obiettivo, scadenza=_date.fromisoformat(args.scadenza),
                prezzo=args.prezzo, spinta=args.spinta, costi_bps=args.costi_bps, percorsi=args.percorsi, fonte=fonte,
                **extra)
    print(json.dumps(e, ensure_ascii=False, indent=2) if args.json else in_markdown(e))
    return 0


def _cmd_warrant(args, config) -> int:
    from datetime import date as _date

    from .warrant import carica, in_markdown, tecnica_recente

    titoli = carica(config.radice / "config" / "warrant.yaml")
    if args.titoli:
        titoli = {k: v for k, v in titoli.items() if k in args.titoli}
    tecnica = tecnica_recente(config.cartella_dati)
    testo = in_markdown(titoli, tecnica, _date.today()) + "\n"
    if not args.prova:
        uscita = config.cartella_dati / "warrant"
        uscita.mkdir(parents=True, exist_ok=True)
        (uscita / "ultimo.md").write_text(testo, encoding="utf-8")
    print(testo, end="")
    return 0


def _cmd_tecnica(args, config) -> int:
    import os

    from .tecnica import esegui, in_markdown

    altro = {}
    if os.environ.get("DESK_FONTE") == "pubblica":  # Actions private ferme: barre dal repo pubblico
        from .mercato_pubblico import URL_BARRE, _leggi_url, barre_da_file

        altro["scarica"] = barre_da_file(_leggi_url(os.environ.get("DESK_URL_BARRE") or URL_BARRE))
    print(in_markdown(esegui(config, scrivi=not args.prova, titoli=args.titoli or None, **altro)), end="")
    return 0


def _cmd_materie_prime(args, config) -> int:
    from .materie_prime import esegui
    print(esegui(config, scrivi=not args.prova), end="")
    return 0


def _cmd_coda_tesi(args, config) -> int:
    from .coda_tesi import esegui
    print(esegui(config, scrivi=not args.prova), end="")
    return 0


def _cmd_guidance(args, config) -> int:
    from .guidance import raccogli
    print(raccogli(config, scrivi=not args.prova), end="")
    return 0


def _cmd_lettore_conti(args, config) -> int:
    """B-320: che cosa è cambiato nel testo dei conti, e il voto della squadra dopo averlo letto."""
    import json
    from datetime import date
    from pathlib import Path

    from . import lettore_conti as lc
    from . import voto_conti as vc

    def documento(origine: str, data: str | None) -> dict:
        percorso, _, url = origine.partition("=")  # file=https://fonte
        return {"dati": Path(percorso).read_bytes(), "data": data, "url": url or None}

    try:
        if args.misura:
            f = config.cartella_dati / "mercato" / "chiusure.json"
            simboli = json.loads(f.read_text(encoding="utf-8")).get("simboli", {}) if f.is_file() else {}
            print(vc.misura(vc.leggi(config.cartella_dati), simboli))
            return 0
        if args.voto is not None:
            if len(args.ticker) != 1 or not args.data:
                raise ValueError("per il voto servono un solo titolo e --data dei conti")
            print(vc.registra(config.cartella_dati, args.ticker[0], date.fromisoformat(args.data), args.voto,
                              args.perche or "", args.autore, args.sorpresa))
            return 0
        if args.trascrizioni:
            schede = [lc.archivia(config, c) for c in lc.dalle_trascrizioni(Path(args.trascrizioni).read_text(encoding="utf-8"))]
            print("\n".join(map(str, schede)) or "Nessuna coppia di trascrizioni nel file.")
            return 0 if schede else 1
        if args.nuovo:
            if len(args.ticker) != 1 or not (args.prima and args.data and args.data_prima):
                raise ValueError("con --nuovo servono un solo titolo, --data, --prima e --data-prima")
            anno = documento(args.anno_prima, args.data_anno_prima) if args.anno_prima else None
            c = lc.confronta_conti(args.ticker[0].upper(), documento(args.nuovo, date.fromisoformat(args.data).isoformat()),
                                   documento(args.prima, date.fromisoformat(args.data_prima).isoformat()), anno)
            print(lc.archivia(config, c).read_text(encoding="utf-8"), end="")
            return 0
        esito = lc.raccogli(config, [t.upper() for t in args.ticker])
    except (ValueError, OSError) as exc:
        print(f"Errore: {exc}")
        return 1
    for s in esito["schede"]:
        print(s.read_text(encoding="utf-8") if len(args.ticker) == 1 else s)
    for t, e in esito["errori"].items():
        print(f"{t}: non confrontato, {e}")
    return 0 if esito["schede"] else 1


def _cmd_setaccio(args, config) -> int:
    """B-319: i nomi del setaccio notturno con la squadra che li studia, o il posto in classifica di un titolo."""
    from . import setaccio_squadre as sq

    if args.verdetto:
        try:
            print(sq.registra_verdetto(args.ticker or "", args.verdetto, args.nota or ""))
        except ValueError as exc:
            print(f"Errore: {exc}")
            return 1
        return 0
    print(sq.scheda_titolo(args.ticker) if args.ticker else sq.riepilogo(config, giorni=args.giorni))
    return 0


def _cmd_coppie(args, config) -> int:
    from pathlib import Path

    from .coppie import esegui
    print(esegui(config, scrivi=not args.prova, csv_dir=Path(args.csv_dir) if args.csv_dir else None), end="")
    return 0


def _cmd_lente(args, config) -> int:
    from .settori import esegui
    print(esegui(config, settore=args.settore, scrivi=not args.prova), end="")
    return 0


def _cmd_lente_semis(args, config) -> int:
    from .lente_semis import esegui
    print(esegui(config, scrivi=not args.prova), end="")
    return 0


def _cmd_lente_salute(args, config) -> int:
    from .lente_salute import SIMBOLI, esegui

    # Solo nel privato. La lente gira anche in desk-calcolo senza il modulo Hub.
    prezzi = None
    if (config.cartella_dati / "hub/storia").is_dir():
        from .hub_storia import prezzi as chiusure
        prezzi = chiusure(config, [*SIMBOLI, "ROP.SW"], date.today(), 450)
    print(esegui(config, prezzi=prezzi, scrivi=not args.prova), end="")
    return 0


def _cmd_scout(args, config) -> int:
    from .scout import esegui, in_markdown, leggi_prezzi

    candidati = {}
    for f in args.prezzi or []:
        candidati.update(leggi_prezzi(Path(f)))
    print(in_markdown(esegui(config, candidati, scrivi=not args.prova)), end="")
    return 0


def _cmd_utili(args, config) -> int:
    from .utili import aggiorna, in_markdown

    print(in_markdown(aggiorna(config, scrivi=not args.prova)), end="")
    return 0


def _cmd_crypto(args, config) -> int:
    from .crypto_sensori import in_markdown, raccogli

    print(in_markdown(raccogli(config, scrivi=not args.prova)))
    return 0


def _cmd_backtest(args, config) -> int:
    import json

    from . import backtest as bt

    percorso = Path(args.file)
    s = bt.leggi_strategia(percorso.read_text(encoding="utf-8"))
    regimi = bt.carica_regimi(config.cartella_dati, scarica=not args.csv)
    if hasattr(s, "componenti"):  # portafoglio di strategie (desk/combinata.py)
        from . import combinata

        esito = combinata.esamina_file(percorso, s, args.csv, regimi=regimi)
    elif hasattr(s, "universo"):  # portafoglio di più simboli (B-006, desk/portafogli.py)
        from . import portafogli as pf

        esito = pf.esamina_multi(pf.carica(s, args.csv), s, regimi=regimi)
    else:
        storico = bt.storico_csv(Path(args.csv)) if args.csv else bt.storico_yahoo(s.ticker, barre=s.barre)
        if s.esecuzione == "apertura":
            s.aperture = (bt.storico_csv(Path(args.csv), nomi=("open", "apertura")) if args.csv
                          else bt.storico_yahoo(s.ticker, "Open"))
        bt.carica_segnale(s, Path(args.csv).parent if args.csv else None)
        esito = bt.esamina(storico, s, regimi=regimi)
    from . import contributo_nucleo

    esito = contributo_nucleo.applica(esito, percorso, config.radice, config.cartella_dati)
    oggi = date.today()
    bt.scrivi_nel_file(percorso, esito, oggi)
    uscita = config.cartella_dati / "backtest"
    uscita.mkdir(parents=True, exist_ok=True)
    (uscita / f"{percorso.stem}.json").write_text(
        json.dumps({"data": oggi.isoformat(), "file": str(percorso), **esito}, ensure_ascii=False, indent=1,
                   default=str), encoding="utf-8")
    # ogni backtest aggiorna il conteggio dei tentativi del desk (prima lo faceva solo la robustezza della domenica)
    from . import robustezza

    reg = robustezza.aggiorna_registro(config.cartella_dati, percorso.parent, oggi)
    print(f"{percorso.name}: Verdetto {esito['verdetto']} ({esito['motivo']}) · tentativi del desk {reg['totale']}")
    return 0


def _cmd_prezzato(args, config) -> int:
    from . import prezzato as pz
    from .alternativi import catene_salvate

    if args.vol:
        if not args.prezzo:
            print("Con --vol serve anche --prezzo.")
            return 2
        giorni = (date.fromisoformat(args.scadenza) - date.today()).days
        if giorni <= 0:
            print("La scadenza è passata.")
            return 2
        r, fonte = pz.da_volatilita(args.prezzo, args.livello, args.vol, giorni, args.carry, args.pendenza), "scrivi la fonte della volatilità"
    else:
        import urllib.request

        from .catena_mattino import URL_BASE
        salvate = pz.catene(catene_salvate(config), lambda: urllib.request.urlopen(
            URL_BASE + "dati/opzioni_catene/ultimo.json", timeout=30).read())
        catena = (salvate.get("catene") or {}).get(args.ticker)
        creato = str(salvate.get("creato") or "")
        r = pz.da_catena(catena, args.scadenza, args.livello, date.fromisoformat(creato[:10])) if catena and creato else None
        if r is None:
            date_viste = ", ".join(list((catena or {}).get("scadenze") or {})) or "nessuna"
            print(f"{args.ticker}: la catena salvata non basta (scadenze: {date_viste}). Usa --prezzo e --vol con una fonte.")
            return 1
        fonte = f"catena delle {creato}"
    print(pz.testo(args.ticker, args.scadenza, args.livello, r, fonte))
    return 0


def _cmd_scenario_macro(args, config) -> int:
    from . import scenario_macro as sc

    p = sc.parametri(config)
    cambi = sc.cambi_eur(config.cartella_dati)
    if args.azione == "dimensiona":
        print(sc.testo_dimensiona(sc.dimensiona(args.ticker, args.ingresso, args.stop, p, cambi), p))
        return 0
    if args.azione == "valida":
        esito = 0
        for f in args.file:
            problemi = sc.valida(Path(f).read_text(encoding="utf-8"), p, cambi, date.today())
            print(f"{f}: " + ("va bene" if not problemi else "; ".join(problemi)))
            esito = esito or (1 if problemi else 0)
        return esito
    for x in sc.elenco(config.radice, config.cartella_dati):
        print(f"{x['data']} {x['ticker']} {x['lato']} stop {x['stop']} obiettivo {x['obiettivo']} · {x['titolo']}")
    return 0


def _cmd_rischio(args, config) -> int:
    import json

    from . import fattori_book, portafoglio, rischio

    impostazioni = config.dati.get("rischio", {}) or {}
    book = portafoglio.ultimo(config)
    oggi = date.fromisoformat(book["data"]) if book.get("data") else date.today()
    if args.scarica:  # in Actions con Yahoo; con DESK_FONTE=pubblica dalle chiusure del repo pubblico (anche da Claude)
        import os

        from .dati import YahooFinance, fonte_predefinita

        if os.environ.get("DESK_FONTE", "").strip().lower() == "pubblica":
            YahooFinance = lambda: fonte_predefinita()  # noqa: E731,N806 - stessa interfaccia chiusure(simbolo, dal)

        from .veglia import sorvegliati, sottostanti

        nomi = rischio.simboli(book, impostazioni) + list((impostazioni.get("sostituti") or {}).values())
        nomi += sorvegliati(config)[2]  # B-020: anche i titoli con tesi, per la soglia della veglia in volatilità
        nomi += list(sottostanti(config).values())  # B-045: la banda del rapporto ETP/sottostante
        nomi += list((config.dati.get("scout", {}) or {}).get("candidati", []) or [])  # candidati dello scout
        nomi += fattori_book.simboli(fattori_book.impostazioni(impostazioni))  # B-083: fattori del modello
        for errore in rischio.aggiorna_storici(config, list(dict.fromkeys(nomi)), YahooFinance().chiusure, oggi,
                                               int(impostazioni.get("giorni_storico", 400))):
            print(f"Storico non disponibile: {errore}", file=sys.stderr)
        lunghi = rischio.simboli_lunghi(impostazioni)  # finestre di stress: fattore e cambio dal 2007
        if lunghi:
            for errore in rischio.aggiorna_storici(config, lunghi, YahooFinance().chiusure, oggi,
                                                   (oggi - date(2007, 1, 1)).days, rischio.LUNGHI):
                print(f"Storico lungo non disponibile: {errore}", file=sys.stderr)
    m = rischio.calcola(book, rischio.carica_storici(config), impostazioni,
                        rischio.carica_storici(config, rischio.LUNGHI))
    ultimo = config.cartella_dati / "ultimo.json"
    regime = json.loads(ultimo.read_text(encoding="utf-8")).get("regime") if ultimo.exists() else None
    m["esposizione"] = rischio.esposizione(book, regime, impostazioni.get("capitale_eur"))
    m["freno"] = rischio.freno(m, impostazioni.get("budget", {}) or {})
    from . import freno_mensile  # PM 22/12: perdita massima mensile; avviso vicino al tetto, freno oltre
    mensile = freno_mensile.da_file(config, freno_mensile.mese_di(oggi))
    freno_mensile.salva(config, mensile)
    m["freno"] += freno_mensile.eventi(mensile)
    m["modello_fattori"] = fattori_book.calcola(book, rischio.carica_storici(config), impostazioni)  # B-083
    m["modello_fattori"]["riga_brief"] = fattori_book.riga_brief(m["modello_fattori"])
    rischio.salva(config, m)
    if m["freno"]:  # nelle allerte: il brief le mette in testa
        from . import veglia

        veglia.salva(config, m["freno"], oggi, "rischio")
    print(rischio.testo(m), end="")
    return 0


def _cmd_societa(args, config) -> int:
    from . import societa

    errori = societa.scarica(config, date.fromisoformat(args.oggi) if args.oggi else date.today())
    for ticker, errore in errori.items():
        print(f"{ticker}: {errore}", file=sys.stderr)
    print(f"Società aggiornate: {len(societa.universo(config)) - len(errori)}, errori: {len(errori)}")
    return 0


def _cmd_contributi(args, config) -> int:
    from . import contributi

    print(contributi.testo(contributi.calcola(config, date.fromisoformat(args.oggi) if args.oggi else date.today())),
          end="")
    return 0


def _cmd_verificabili(args, config) -> int:
    from . import verificabili

    d = verificabili.calcola(config, date.fromisoformat(args.oggi) if args.oggi else date.today())
    verificabili.scrivi(config, d)
    print(verificabili.testo(d), end="")
    return 0


def _cmd_misure(args, config) -> int:
    from . import misure

    m = misure.calcola(config, date.fromisoformat(args.oggi) if args.oggi else date.today())
    misure.salva(config, m)
    print(misure.testo(m), end="")
    return 0


def _cmd_salute(args, config) -> int:
    from .salute import controlli, testo

    oggi = date.fromisoformat(args.oggi) if args.oggi else date.today()
    esiti = controlli(config, oggi)
    print(testo(esiti, oggi), end="")
    return 0


def _cmd_pacchetto_fatto(args, config) -> int:
    from .salute import pacchetto_di_oggi

    oggi = date.fromisoformat(args.oggi) if args.oggi else date.today()
    print("fatto=si" if pacchetto_di_oggi(config, oggi) else "fatto=no")
    return 0


def _cmd_idee_segnali(args, config) -> int:
    import json as _json
    import tempfile

    from . import idee_segnali
    from .mercato_pubblico import FontePubblica
    dati = _json.loads((config.cartella_dati / "paper" / "ultimo.json").read_text(encoding="utf-8"))
    chiusure = {t: s.get("chiusure") or {} for t, s in (FontePubblica().dati.get("simboli") or {}).items()}
    oggi = date.today()
    radice = config.radice if args.scrivi else Path(tempfile.mkdtemp())
    scritti = idee_segnali.scrivi(dati, chiusure, oggi, radice)
    print("\n".join(str(f.relative_to(radice)) for f in scritti) or "Nessun ingresso nuovo delle strategie promosse.")
    return 0


def _cmd_paper(args, config) -> int:
    from . import paper

    esito = paper.esegui(config, date.fromisoformat(args.oggi) if args.oggi else None, args.csv,
                         leghe=("trade",) if args.solo_trade else None)
    if args.pagella:
        paper.in_pagella(Path(args.pagella), esito)
    print(paper.testo(esito))
    return 0


def _cmd_copertura(args, config) -> int:
    import os

    from . import copertura
    from .mercato_pubblico import URL_BARRE, URL_PREDEFINITO, _leggi_url

    try:
        testo = copertura.esegui(config, args.gamba, args.candidati,
                                 chiusure=_leggi_url(os.environ.get("DESK_URL_CHIUSURE") or URL_PREDEFINITO),
                                 barre=_leggi_url(os.environ.get("DESK_URL_BARRE") or URL_BARRE),
                                 scrivi=not args.solo_stampa)
    except (ValueError, OSError) as e:
        print(f"Copertura non calcolata: {e}", file=sys.stderr)
        return 1
    print(testo)
    return 0


def _cmd_regole_hub(args, config) -> int:
    """B-062: verdetti del banco di prova sulle regole tecniche di Hub (dati/banco/regole_hub.json)."""
    from hub.backend.esplora_misurata import universo

    from . import mercato_pubblico as mp
    from . import regole_hub as rh

    e = (config.dati.get("hub", {}) or {}).get("esplora", {}) or {}
    dati = mp.FontePubblica().dati
    simboli = [t for t, _ in universo(config.radice)]
    esito = rh.esegui(dati.get("simboli") and {k: v.get("chiusure") or {} for k, v in dati["simboli"].items()} or {},
                      simboli, e.get("banco"), fonte=f"chiusure del repo pubblico del {str(dati.get('generato'))[:10]}")
    print(f"Universo {esito['universo']} titoli, {esito['dal']} – {esito['al']}")
    for k, r in esito["regole"].items():
        print(f"- {k}: {r['verdetto']} — {r['motivo']}")
    if args.scrivi:
        rel = e.get("regole") or "dati/banco/regole_hub.json"
        f = rh.scrivi(esito, config.radice / rel, rel)
        print(f"Scritto {f}")
    return 0


def _cmd_chiusure_csv(args, config) -> int:
    from . import mercato_pubblico as mp

    dati = mp.FontePubblica().dati
    scritti = mp.in_csv(dati, Path(args.cartella))
    print(f"{len(scritti)} simboli in {args.cartella} (chiusure pubbliche del {dati.get('generato')})")
    return 0


def _cmd_simboli_pubblici(args, config) -> int:
    from . import mercato_pubblico as mp

    f = Path(args.cartella) / mp.FILE_SIMBOLI if args.cartella else None
    pubblico = mp.leggi_simboli(f) if f else mp.elenco_in_rete()
    mancano = mp.mancanti(config, pubblico)
    if not mancano:
        print(f"Elenco pubblico completo: {len(pubblico)} simboli.")
        return 0
    if f and args.aggiungi:  # aggiunge soltanto: un simbolo che esiste solo nel pubblico resta
        note = [r for r in f.read_text(encoding="utf-8").splitlines() if r.startswith("#")]
        f.write_text("\n".join(note + sorted({*pubblico, *mancano})) + "\n", encoding="utf-8")
        print(f"Aggiunti a {f}: {', '.join(mancano)}")
        return 0
    print(mp.avviso_mancanti(mancano))
    return 1


def _cmd_ordini_limite(args, config) -> int:
    from . import ordini_limite as ol

    esito = ol.esegui(config, Path(args.barre) if args.barre else None, con_studio=not args.solo_ordini)
    if args.scrivi:
        ol.scrivi(config, esito)
    print(ol.in_markdown(esito["ordini"], esito["studio"]))
    return 0


def _cmd_guida_ricavi(args, config) -> int:
    import json

    from . import guida_ricavi as gr

    if args.sec:
        e = gr.raccogli(config)
        print(f"Guide lette: {len(e['titoli'])}, errori: {len(e['errori'])}")
        return 0
    archivi = sorted((config.cartella_dati / "stime").glob("????-??-??.json"))
    if not archivi:
        print("Nessuna stima in dati/stime/: prima `desk mattino-importa`.", file=sys.stderr)
        return 1
    e = json.loads(archivi[-1].read_text(encoding="utf-8"))
    print(gr.in_markdown(gr.leggi(config), e["foto"], date.fromisoformat(e["data"])))
    return 0


def _cmd_simulati(args, config) -> int:
    from . import simulati

    if args.tutte:
        from . import mercato_pubblico, simulati_doppi, simulati_ritardo, simulati_settori, simulati_tutte

        pubblico = mercato_pubblico._leggi_url(os.environ.get("DESK_URL_CHIUSURE") or mercato_pubblico.URL_PREDEFINITO)
        tutte = simulati_tutte.esegui(config, pubblico)
        print(simulati_tutte.testo(tutte))
        print(simulati_settori.testo(simulati_settori.esegui(config, pubblico, tutte)))
        print(simulati_doppi.testo(simulati_doppi.esegui(config, pubblico)))
        print(simulati_ritardo.testo(simulati_ritardo.esegui(config, pubblico)))
        return 0
    if args.vaglio:
        from . import simulati_vaglio

        print(simulati_vaglio.testo(simulati_vaglio.aggiorna(config)))
        return 0
    if args.valida:
        from . import simulati_lezioni

        file, registro = simulati.tutti(config, gemelli=False), simulati_lezioni.carica(config)
        for f, g in file:
            print(f"{f.name}: ok ({len(g['operazioni'])} operazioni)")
        prezzi, _ = simulati.archivio(config.cartella_dati, date.today())
        barre = simulati.carica_barre(config)
        fermate = [v for v in simulati_lezioni.blocca([g for _, g in file], registro, barre, config) if not v["deroga"]]
        for v in fermate:
            print(f"Fermata da {v['lezione']}: {v['ticker']} in {v['portafoglio']}, {v['motivo']}", file=sys.stderr)
        ultimo = config.cartella_dati / "portafogli_simulati" / "ultimo.json"
        portafogli = json.loads(ultimo.read_text(encoding="utf-8"))["portafogli"] if ultimo.is_file() else []
        portafogli = [p for p in portafogli if not p.get("gemello_di")]
        s = simulati_lezioni.scheda(portafogli, registro, simulati.con_chiusure_vere(prezzi, barre), barre, date.today())
        from . import previsioni

        elenco = previsioni.carica(config)
        fp = config.cartella_dati / "portafogli_simulati" / "previsioni.json"
        misure = json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else {}
        rp = previsioni.riepilogo(elenco, misure, date.today())
        print(f"_previsioni.yaml: ok ({len(elenco)} previsioni)")
        for k in rp["da_spiegare"]:
            print(f"Previsione da spiegare{' (in ritardo)' if k in rp['in_ritardo'] else ''}: {k}", file=sys.stderr)
        for k in s["da_scrivere"]:
            print(f"Revisione da scrivere{' (in ritardo)' if k in s['in_ritardo'] else ''}: {k}", file=sys.stderr)
        return 1 if fermate or s["in_ritardo"] or rp["in_ritardo"] else 0
    if args.pubblica or os.environ.get("DESK_FONTE") == "pubblica":
        try:
            print(f"Chiusure e barre pubbliche del {simulati.aggiorna_barre_pubbliche(config)}", file=sys.stderr)
        except (OSError, ValueError, KeyError) as exc:
            print(f"Barre pubbliche non lette ({exc}): uso quelle salvate", file=sys.stderr)
    if args.scarica:  # solo in Actions: barre del giorno per stop e gap
        titoli = [t for t in simulati.simboli(config) if not t.endswith("=X")]
        for errore in simulati.aggiorna_barre(config, titoli, simulati.barre_yahoo):
            print(f"Barre non disponibili: {errore}", file=sys.stderr)
    esito = simulati.esegui(config, date.fromisoformat(args.oggi) if args.oggi else None)
    print(simulati.testo(esito))
    from .hub_portafogli import aggiorna as portafogli_hub

    print(portafogli_hub(config), file=sys.stderr)
    from .pesi_storici import aggiorna as pesi_cambio

    print(pesi_cambio(config), file=sys.stderr)
    return 0


def _cmd_selezione(args, config) -> int:
    from . import selezione as sel

    ret, conf = sel.carica_curve(config.cartella_dati / "backtest")
    wf, scelte = sel.selezione_walk_forward(ret, conf, dal=args.dal)
    nomi = [n for n in ret.columns if any(n.endswith(x) for x in args.strategie)]
    poi = sel.col_senno_di_poi(ret, nomi)
    da = args.da or str(wf.index.min().date())
    print(f"Dal {da}. Scelta anno per anno: {sel.riassunto(wf[da:])}")
    print(f"Col senno di poi ({', '.join(nomi)}): {sel.riassunto(poi[da:])}")
    for anno, s in scelte.items():
        print(anno, len(s), ", ".join(x[11:] for x in s))
    return 0


def _cmd_contributo_nucleo(args, config) -> int:
    import json

    from . import contributo_nucleo as cn

    if args.scrivi:
        print(f"Contributo scritto in {cn.scrivi(config.cartella_dati / 'backtest', config.radice, config.cartella_dati)} esiti")
        return 0
    righe = cn.rileggi(config.cartella_dati / "backtest", config.radice, config.cartella_dati, args.schede or None)
    print(json.dumps(righe, ensure_ascii=False, indent=1) if args.json else cn.tabella(righe), end="")
    return 0


def _cmd_robustezza(args, config) -> int:
    import json

    from . import backtest as bt
    from . import paper, robustezza

    oggi = date.today()
    cartella = config.radice / "idee" / "strategie"
    file = [Path(f) for f in args.file] or robustezza.promosse(cartella)
    reg = robustezza.aggiorna_registro(config.cartella_dati, cartella, oggi)
    uscita = config.cartella_dati / "backtest" / "robustezza"
    uscita.mkdir(parents=True, exist_ok=True)
    provati = {}
    for f in file:
        try:
            s = bt.leggi_strategia(f.read_text(encoding="utf-8"))
            base = paper._parametri(config.cartella_dati, f, s)
            e = robustezza.esamina(paper._storici(s, args.csv), s, base, reg["totale"])
        except Exception as ex:  # una strategia rotta non ferma le altre
            print(f"{f.name}: errore {type(ex).__name__}: {ex}")
            continue
        provati[f.stem] = len(e["vicini"])
        robustezza.scrivi_nel_file(f, e, oggi)
        (uscita / f"{f.stem}.json").write_text(json.dumps({"data": oggi.isoformat(), **e}, ensure_ascii=False,
                                                          indent=1, default=str), encoding="utf-8")
        print(f"{f.name}: {e['esito']}" + (f" ({'; '.join(e['motivi'])})" if e["motivi"] else ""))
    reg = robustezza.aggiorna_registro(config.cartella_dati, cartella, oggi, provati)
    print(f"Varianti provate da tutto il desk: {reg['totale']}")
    return 0


def _cmd_storici(args, config) -> int:  # pragma: no cover - rete, gira solo in Actions
    import os
    import time
    from urllib.request import Request, urlopen

    from . import storici_insider
    from .fonti_quant import UA_PREDEFINITO

    def scarica(url: str) -> bytes:
        ua = os.environ.get("SEC_USER_AGENT") or UA_PREDEFINITO
        with urlopen(Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"}), timeout=180) as r:
            dati = r.read()
        time.sleep(0.5)
        return dati

    fatti = storici_insider.aggiorna(config.cartella_dati / "storici", scarica)
    print(f"Archivio insider fino a {fatti.get('fino_al')}; trimestri: {len(fatti['fatti'])}; "
          f"mancanti: {', '.join(fatti['mancanti']) or 'nessuno'}")
    return 0


def _cmd_brief_email(args, config) -> int:
    from .posta import brief_html
    sorgente = Path(args.file)
    html = brief_html(sorgente.read_text(encoding="utf-8"), config, titolo=sorgente.stem)
    Path(args.uscita).write_text(html, encoding="utf-8")
    print(f"Email del brief salvata in {args.uscita}")
    return 0


def _cmd_dibattito(args, config) -> int:
    from . import dibattito

    if args.pagella:
        print(dibattito.pagella(config))
        return 0
    if not args.file:
        print("Serve la nota del dossier (oppure --pagella).")
        return 2
    testo = Path(args.file).read_text(encoding="utf-8")
    problemi = dibattito.controlla(testo)
    if problemi:
        print("Dibattito toro/orso incompleto:\n" + "\n".join(f"- {p}" for p in problemi))
        return 1
    e = dibattito.esito(testo)
    num = lambda x: f"{x:.2f}".replace(".", ",")
    print(f"Dibattito completo: probabilità {num(e['prima'])} → {num(e['dopo'])} "
          f"({e['variazione_punti']:+g} punti)".replace(".", ","))
    return 0


def _cmd_html(args, config) -> int:
    from .pacchetto import in_html

    sorgente = Path(args.file)
    html = in_html(sorgente.read_text(encoding="utf-8"), titolo=sorgente.stem)
    if args.uscita:
        Path(args.uscita).write_text(html, encoding="utf-8")
        print(f"HTML salvato in {args.uscita}")
    else:
        sys.stdout.write(html)
    return 0


def _cmd_tesi(args, config) -> int:
    reg = Registro(config.cartella_tesi)
    if args.azione == "lista":
        elenco = reg.tutte() if args.tutte else reg.aperte()
        if not elenco:
            print("Nessuna tesi nel registro." if args.tutte else "Nessuna tesi aperta.")
        for t in elenco:
            print(f"{t.id:40} {t.stato.value:13} {t.direzione.value:8} conv {t.convinzione}/5  {t.titolo}")
    elif args.azione == "mostra":
        print(reg._percorso(args.id).read_text(encoding="utf-8"))
    elif args.azione == "nuova":
        direzione = Direzione(args.direzione)
        t = Tesi(id=crea_id(args.ticker, direzione.value), ticker=args.ticker, titolo=args.titolo,
                 direzione=direzione)
        print(f"Bozza creata: {reg.crea(t)} (aprila e compila i campi)")
    elif args.azione == "da-nota":
        from . import backtest as bt
        from .analisi import importa

        if args.senza_livelli:
            storico = None
        elif args.csv:
            storico = lambda _t: bt.storico_csv(Path(args.csv))  # noqa: E731
        else:  # pragma: no cover - rete
            storico = bt.storico_yahoo
        import json as _json

        from .analisi import guardia_probabilita, tesi_da_nota
        f_storici = Path("dati") / "rischio" / "storici.json"
        try:
            storici = _json.loads(f_storici.read_text(encoding="utf-8")) if f_storici.is_file() else {}
        except ValueError:
            storici = {}
        from .controllo_dossier import controlla_file
        errori = [a for a in controlla_file(Path(args.file), ticker=args.ticker) if a.grave]
        for a in errori:
            print(a)
        if errori and args.rigida:
            raise SystemExit(1)
        avviso = guardia_probabilita(tesi_da_nota(Path(args.file), fonte=args.fonte, ticker=args.ticker), storici)
        if avviso:
            print(avviso)
            if args.rigida:
                raise SystemExit(1)
        t, percorso = importa(Path(args.file), reg, fonte=args.fonte, storico=storico, ticker=args.ticker)
        print(f"Tesi in bozza {t.id} salvata in {percorso}")
        from .analisi import SOGLIA_VANTAGGIO_CASO, avviso_caso, esente_dalla_regola_del_caso, vantaggio_sul_caso

        calcolo = None if esente_dalla_regola_del_caso(t) else vantaggio_sul_caso(t, storici)
        if calcolo:  # 22/12: la p del caso si scrive nella tesi; sotto +0,03 nasce in osservazione
            t = reg.carica(t.id)
            t.probabilita_caso = calcolo[0]
            reg.salva(t)
            if calcolo[1] < SOGLIA_VANTAGGIO_CASO - 1e-9:
                print(avviso_caso(t, *calcolo))
                t = reg.cambia_stato(t.id, Stato.osservazione, "Regola del caso: vantaggio "
                                     f"{calcolo[1]:+.3f}".replace(".", ",") + " sotto +0,03.")
                print(f"{t.id}: ora {t.stato.value}")
        else:
            print("Probabilità del caso non calcolabile (storia o condizione mancanti): calcolala con "
                  "`prob_condizione` prima del critico.")
        if t.probabilita_codice is not None:
            print(t.diario[-1].nota)
    elif args.azione == "nota":
        reg.aggiungi_nota(args.id, args.testo, args.prezzo)
        print("Nota aggiunta al diario.")
    elif args.azione == "stato":
        from .analisi import SOGLIA_VANTAGGIO_CASO, avviso_caso, carica_storici, esente_dalla_regola_del_caso, \
            vantaggio_sul_caso

        nuovo, motivo = Stato(args.stato), args.motivo or ""
        if nuovo in (Stato.attiva, Stato.in_revisione):  # 22/12: senza vantaggio sul caso la tesi resta in osservazione
            t0 = reg.carica(args.id)
            calcolo = None if esente_dalla_regola_del_caso(t0) else \
                vantaggio_sul_caso(t0, carica_storici(config.cartella_dati))
            if calcolo and calcolo[1] < SOGLIA_VANTAGGIO_CASO - 1e-9:
                if not args.deroga:
                    print(avviso_caso(t0, *calcolo) + f" Usa `desk tesi stato {t0.id} osservazione`, "
                          "oppure --deroga «motivo» se PM decide altrimenti.")
                    raise SystemExit(1)
                motivo = f"{motivo} Deroga alla regola del caso ({calcolo[1]:+.3f}): {args.deroga}".strip()
        t = reg.cambia_stato(args.id, nuovo, motivo)
        print(f"{t.id}: ora {t.stato.value}")
    elif args.azione == "valida":
        tutte = reg.tutte()  # solleva un errore leggibile se un file è malformato
        print(f"Registro valido: {len(tutte)} tesi, {len([t for t in tutte if t.aperta])} aperte.")
        from .punteggi import interpreta

        for t in tutte:  # 22/12: una condizione che la pagella non legge resta senza esito per sempre
            if t.aperta and t.probabilita is not None and not interpreta(t.condizione_successo, t.data_verifica):
                print(f"Attenzione: {t.id} ha una condizione di successo non leggibile dalla pagella "
                      f"(«chiusura >= N entro la data», «X chiude il GG/MM/AAAA sopra|sotto N», «... tra A e B»).")
        from .analisi import (SOGLIA_VANTAGGIO_CASO, avviso_caso, carica_storici, esente_dalla_regola_del_caso,
                              vantaggio_sul_caso)

        storici = carica_storici(config.cartella_dati)
        for t in tutte:  # 22/12: tesi aperte del desk che non battono il caso di 3 punti e non sono in osservazione
            if t.aperta and t.stato != Stato.osservazione and not esente_dalla_regola_del_caso(t):
                calcolo = vantaggio_sul_caso(t, storici)
                if calcolo and calcolo[1] < SOGLIA_VANTAGGIO_CASO - 1e-9:
                    print("Attenzione: " + avviso_caso(t, *calcolo))
        from . import strumento_ue

        for riga in strumento_ue.avvisi([t for t in tutte if t.aperta], sorted(Path("idee").glob("*/*.md")),
                                        strumento_ue.carica()):
            print(riga)
    elif args.azione == "vantaggi":  # 22/12: due vantaggi e valore atteso in euro per le tesi long del desk
        from .analisi import carica_storici, esente_dalla_regola_del_caso
        from .contro_consenso import volatilita_storica
        from .valore_tesi import beta_corretto, beta_settimanale, costi_eur, in_markdown, misura

        storici = carica_storici(config.cartella_dati)
        capitale = float((config.dati.get("ombra") or {}).get("taglia_eur", 1000))
        vn_cfg = config.dati.get("valore_netto") or {}
        r_sr = vn_cfg.get("tasso_senza_rischio")
        r_mkt = float((vn_cfg.get("confronto") or {}).get("rendimento_azioni", 0.08))
        mercato = storici.get("SPY") or {}
        righe = []
        for t in reg.tutte():
            if not t.aperta or esente_dalla_regola_del_caso(t) or t.direzione != Direzione.long:
                continue
            serie = storici.get(t.ticker)
            if not serie:
                continue
            m = misura(t, serie[max(serie)], volatilita_storica(serie), date.today(), capitale,
                       costi_eur(t.ticker, capitale, config.dati), args.percorsi,
                       beta=beta_corretto(beta_settimanale(serie, mercato)) if mercato else None,
                       tasso_senza_rischio=r_sr, rendimento_mercato=r_mkt)
            if not m:
                continue
            righe.append((t.id, m))
            if args.scrivi:
                t.vantaggi = m
                reg.salva(t)
        righe.sort(key=lambda r: -(r[1]["va_eur_desk"] or -1e9))
        testo = (f"# Vantaggi delle tesi long del desk ({date.today():%d/%m/%Y})\n\nTaglia {capitale:.0f} €; "
                 "valori attesi da simulazione (`desk/valore_tesi.py`), senza dividendi. Long cieca = deriva 8% "
                 "l'anno.\n\n" + in_markdown(righe))
        cartella = config.cartella_dati / "tesi_vantaggi"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.md").write_text(testo, encoding="utf-8")
        print(testo, end="")
    elif args.azione == "netto":  # 22/12 (B-217): dopo tasse, costi e cambio, contro lo stesso capitale nel nucleo
        from .analisi import carica_storici, esente_dalla_regola_del_caso
        from .contro_consenso import volatilita_storica
        import yaml as _yaml

        from .valore_netto import dividendo_e_paese, in_markdown as netto_md, misura_netto, parametri
        from .valore_tesi import costi_eur

        storici = carica_storici(config.cartella_dati)
        par = parametri(config.dati)
        capitale = float((config.dati.get("ombra") or {}).get("taglia_eur", 1000))
        f_div = Path("config/dividendi.yaml")
        cfg_div = _yaml.safe_load(f_div.read_text(encoding="utf-8")) if f_div.is_file() else {}
        righe, senza = [], []
        for t in reg.tutte():
            if not t.aperta or esente_dalla_regola_del_caso(t) or t.direzione == Direzione.neutrale:
                continue
            serie = storici.get(t.ticker)
            if not serie:
                senza.append(t.id)
                continue
            div, paese = dividendo_e_paese(t.ticker, serie[max(serie)], config.cartella_dati, cfg_div)
            m = misura_netto(t, serie[max(serie)], volatilita_storica(serie), date.today(), capitale,
                             costi_eur(t.ticker, capitale, config.dati), par, div, paese, args.percorsi)
            if not m:
                continue
            righe.append((t.id, m))
            if args.scrivi:
                t.netto = m
                reg.salva(t)
        righe.sort(key=lambda r: -(r[1].get("scarto_anno_tenuto_eur") if r[1].get("scarto_anno_tenuto_eur") is not None
                                    else -1e9))
        n_sup = sum(1 for _, m in righe if m["supera_confronto"])
        nome = par["confronto"].get("nome", "S&P 500")
        dopo = ("torna nel confronto fino alla verifica (colonna «Poi nel confronto»); il «Valore atteso» è "
                "l'ordine da solo, con i soldi fermi come nel Conto piccolo" if par.get("reinveste_dopo_uscita", True)
                else "resta in liquidità fino alla verifica, come nel Conto piccolo")
        testo = (f"# Tesi dopo tasse, costi e cambio contro l'{nome} tenuto ({date.today():%d/%m/%Y})\n\n"
                 f"Taglia {capitale:.0f} €, verifica alla data della tesi (`desk/valore_netto.py`, parametri in "
                 f"`config/desk.yaml` → `valore_netto`). Superano l'{nome} **{n_sup} su {len(righe)}**. "
                 "La «p che servirebbe» è la probabilità della condizione, a pari volatilità e stop, con cui il valore "
                 f"atteso dopo le tasse eguaglia l'{nome} («nessuna» = nessuna deriva tra −200% e +200% basta). "
                 f"Dopo un'uscita anticipata il capitale {dopo}. Ordine per «Scarto per anno tenuto» (B-247): lo "
                 "scarto contro il confronto diviso per gli anni in cui il titolo si tiene davvero. Il nucleo resta "
                 "come metro storico.\n\n"
                 f"**Difetto del metodo v1 (24/12, docs/metodo-desk.md):** "
                 f"{sum(1 for _, m in righe if m.get('dividendo_contato_due_volte'))} tesi con `dividendo_nella_p: false` "
                 "possono contare il dividendo due volte (certo solo per "
                 f"{sum(1 for _, m in righe if m.get('correzione_certa'))}, le p che partono dalla long cieca; per le p "
                 "scritte a mano è il caso peggiore, segnato con *). L'ultima colonna dà lo scarto con il dividendo contato una volta: "
                 f"con quello superano l'{nome} **{sum(1 for _, m in righe if m.get('supera_confronto_dividendo_una_volta'))} "
                 f"su {len(righe)}**. Dove è certo, è il numero da usare fino alla versione 2.\n\n"
                 + netto_md(righe)
                 + (f"\nSenza prezzi in `dati/rischio/storici.json`: {', '.join(senza)}.\n" if senza else ""))
        cartella = config.cartella_dati / "tesi_netto"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.md").write_text(testo, encoding="utf-8")
        print(testo, end="")
    elif args.azione == "deriva":
        from . import tesi_deriva

        print(tesi_deriva.in_markdown(tesi_deriva.raccogli(config)), end="")
        return 0
    elif args.azione == "punteggi":
        from .punteggi import aggiorna

        print(f"Pagella salvata in {aggiorna(config)}")
    elif args.azione == "controlla":
        from .dati import fonte_predefinita

        aperte = reg.aperte()
        quot = fonte_predefinita().quotazioni([t.ticker for t in aperte]) if aperte else {}
        allarmi = controlla(aperte, {k: v.prezzo for k, v in quot.items()}, date.today(),
                            int(config.brief.get("giorni_catalizzatori", 7)))
        print("\n".join(f"[{a.tipo}] {a.messaggio}" for a in allarmi) or "Nessun allarme.")
    return 0


def costruisci_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="desk", description="AI Desk: motore dati e registro delle tesi")
    p.add_argument("-v", "--verboso", action="store_true")
    sub = p.add_subparsers(dest="comando", required=True)

    d = sub.add_parser("dati", help="scarica quotazioni, controlla le tesi, salva il pacchetto in dati/")
    d.set_defaults(func=_cmd_dati)

    cp = sub.add_parser("chiusure-pubbliche",
                        help="repo pubblico: scarica le chiusure dei simboli di config/simboli_mercato.txt")
    cp.add_argument("--simboli", default="config/simboli_mercato.txt")
    cp.add_argument("--uscita", default="dati/mercato/chiusure.json")
    cp.set_defaults(func=_cmd_chiusure_pubbliche)

    mpub = sub.add_parser("mattino-pubblico", help="repo pubblico: macro, banche centrali, FX, materie, calendario conti")
    mpub.set_defaults(func=_cmd_mattino_pubblico)
    spub = sub.add_parser("sensori-pubblici", help="repo pubblico: opzioni, Polymarket e settori (B-270)")
    spub.set_defaults(func=_cmd_sensori_pubblici)
    cop = sub.add_parser("catene-opzioni", help="repo pubblico: catene di opzioni per l'Hub, solo a Wall Street aperta (B-281)")
    cop.set_defaults(func=_cmd_catene_opzioni)
    sho = sub.add_parser("sconto-holding", help="sconto delle società di partecipazioni contro la loro fascia solita (B-212)")
    sho.set_defaults(func=_cmd_sconto_holding)
    pl_ = sub.add_parser("pagella-letture", help="pagella delle letture macro e cambi contro «resta tutto com'è»")
    pl_.set_defaults(func=_cmd_pagella_letture)
    cz_ = sub.add_parser("condizioni", help="registro unico delle condizioni di ritorno delle squadre: scattate e vicine")
    cz_.add_argument("--valida", action="store_true", help="controlla solo config/condizioni.yaml, senza rete")
    cz_.add_argument("--oggi", help="data del controllo (AAAA-MM-GG), per prove")
    cz_.set_defaults(func=_cmd_condizioni)
    ad = sub.add_parser("adr", help="effetto del cambio su utile e obiettivo di chi è quotato in una valuta e ha i conti in un'altra (B-273)")
    ad.add_argument("ticker", nargs="?", help="il conto di un titolo solo; senza, tutte le tesi aperte")
    ad.add_argument("--utile", type=float, help="per azione ordinaria, nella valuta del bilancio")
    ad.add_argument("--cambio-base", type=float, help="cambio con cui è scritto quell'utile: valuta del prezzo per una del bilancio")
    ad.add_argument("--cambio", type=float, help="cambio di oggi, se non si vuole quello del mattino")
    ad.add_argument("--multiplo", type=float, help="P/E della tesi: aggiunge il valore per titolo")
    ad.add_argument("--azioni", type=float, help="azioni ordinarie per titolo, se manca in config/adr.yaml")
    ad.add_argument("--riga", action="store_true", help="solo le tesi spostate dal cambio di almeno il 5%%")
    ad.set_defaults(func=_cmd_adr)
    ts = sub.add_parser("tesorerie", help="valore per azione, warrant compresi, delle società con cripto in cassa (B-253)")
    ts.add_argument("ticker", nargs="?", help="con --moneta e --prezzo: prova a mano, non scrive file")
    ts.add_argument("--moneta", type=float, help="prezzo della moneta in dollari")
    ts.add_argument("--prezzo", type=float, help="prezzo dell'azione in dollari")
    ts.add_argument("--riga", action="store_true", help="solo la riga per il brief, vuota senza segnali")
    ts.set_defaults(func=_cmd_tesorerie)
    igr = sub.add_parser("ingressi", help="livelli d'ingresso delle liste d'attesa sulle chiusure pubbliche (B-196)")
    igr.set_defaults(func=_cmd_ingressi)
    dfd = sub.add_parser("date-fda", help="le nostre probabilità sulle decisioni FDA contro la frequenza storica")
    dfd.set_defaults(func=_cmd_date_fda)
    prd = sub.add_parser("previsioni-data", help="tutte le previsioni a data contro la regola di base, e gli esiti da scrivere (B-290)")
    prd.set_defaults(func=_cmd_previsioni_data)
    flz = sub.add_parser("filone", help="filone delle revisioni delle stime: segnali, registro del lunedì ed esiti (B-205)")
    flz.add_argument("azione", choices=["revisioni", "valuta"])
    flz.add_argument("--registra", action="store_true", help="aggiunge i segnali di oggi al registro (solo lunedì, prima delle 12 UTC)")
    flz.set_defaults(func=_cmd_filone)
    rmb = sub.add_parser("rimborsi", help="quando i creditori delle convertibili possono chiedere i soldi, contro cassa e bitcoin (B-220)")
    rmb.set_defaults(func=_cmd_rimborsi)
    mimp = sub.add_parser("mattino-importa", help="riporta dal repo pubblico i dati macro, FX, materie e calendario")
    mimp.set_defaults(func=_cmd_mattino_importa)
    cat = sub.add_parser("catena-mattino", help="controllo unico della catena del mattino nel repo pubblico")
    cat.add_argument("--radice", help="cartella locale del repo pubblico (senza: raw di GitHub)")
    cat.add_argument("--oggi", help="AAAA-MM-GG")
    cat.add_argument("--json", action="store_true")
    cat.add_argument("--riga", action="store_true", help="solo la riga per il brief (vuota se tutto c'è)")
    cat.set_defaults(func=_cmd_catena_mattino)
    qac = sub.add_parser("quota-actions", help="minuti di Actions privati del mese contro la quota (config quota_actions)")
    qac.add_argument("--oggi", help="AAAA-MM-GG")
    qac.add_argument("--json", action="store_true")
    qac.add_argument("--riga", action="store_true", help="solo la riga per il brief (vuota se sotto soglia)")
    qac.set_defaults(func=_cmd_quota_actions)
    fmm = sub.add_parser("freno-mensile", help="perdita del mese contro il tetto mensile (rischio.budget in config/desk.yaml)")
    fmm.add_argument("--mese", help="AAAA-MM (senza: il mese di oggi)")
    fmm.add_argument("--json", action="store_true")
    fmm.set_defaults(func=_cmd_freno_mensile)
    ppp = sub.add_parser("piano-paper", help="il piano unico di gennaio in paper (piani/gennaio-2027.yaml)")
    ppp.add_argument("--radice", help="cartella locale di desk-calcolo invece del raw di GitHub")
    ppp.add_argument("--piano", action="append",
                     help="file del piano (ripetibile; di base piani/gennaio-2027.yaml); con più piani anche il confronto")
    ppp.add_argument("--oggi", help="AAAA-MM-GG")
    ppp.add_argument("--json", action="store_true")
    ppp.set_defaults(func=_cmd_piano_paper)
    dst = sub.add_parser("decisioni-strategie", help="salva le decisioni sulle strategie quando cambiano (B-235)")
    dst.set_defaults(func=_cmd_decisioni_strategie)
    ibl = sub.add_parser("importi-bloccati", help="quali testi del desk il filtro degli importi ferma oggi (dati veri)")
    ibl.set_defaults(func=_cmd_importi_bloccati)

    ixc = sub.add_parser("indice-corsa", help="B-166: segna la corsa di un workflow del repo pubblico per l'Hub")
    ixc.add_argument("--flusso", required=True, help="file del workflow, es. mattino.yml")
    ixc.add_argument("--esito", required=True, help="success, failure o cancelled (job.status)")
    ixc.add_argument("--file", action="append", help="file scritti dalla corsa (ripetibile)")
    ixc.add_argument("--da-git", action="store_true", help="aggiunge i file di dati/ cambiati secondo git status")
    ixc.set_defaults(func=_cmd_indice_corsa)

    c = sub.add_parser("cruscotto", help="crea dati/cruscotto/index.html dai dati locali")
    c.add_argument("--cockpit", action="store_true",
                   help="scarica prima il payload pubblico del cockpit del regime (unica chiamata di rete)")
    c.set_defaults(func=_cmd_cruscotto)

    hp = sub.add_parser("hub-portafogli", help="portafogli del desk per l'Hub (modello in quantità finte, simulati, watchlist)")
    hp.set_defaults(func=_cmd_hub_portafogli)

    hs = sub.add_parser("hub-storia", help="storia giornaliera dei prezzi per l'Hub (dati/hub/storia/)")
    hs.set_defaults(func=_cmd_hub_storia)
    dec = sub.add_parser("decadimento", help="B-188: congela le soglie di decadimento delle promosse e mostra lo stato")
    dec.set_defaults(func=_cmd_decadimento)

    for nome, descrizione in (
        ("ottimizzatore", "confronta minima varianza, parità di rischio e pesi uguali fuori campione"),
        ("cot", "posizionamento CFTC e percentili degli ultimi tre anni"),
    ):
        comando = sub.add_parser(nome, help=descrizione)
        comando.add_argument("--oggi", help="data di riferimento AAAA-MM-GG")
        comando.set_defaults(func=_cmd_hub)
    book = sub.add_parser("portafoglio", help="valuta le posizioni dichiarate con l'ultimo pacchetto locale")
    book.set_defaults(func=_cmd_portafoglio)
    om = sub.add_parser("ombra", help="gemello ombra: quanto renderebbero le proposte del desk, seguite o no")
    om.set_defaults(func=_cmd_ombra)
    es = sub.add_parser("eseguiti", help="registra gli eseguiti del PM (JSON) e aggiorna il book")
    es.add_argument("--json", required=True)
    es.set_defaults(func=_cmd_eseguiti)

    vg = sub.add_parser("veglia", help="controllo breve di book e tesi; scrive dati/allerte/ solo se serve")
    vg.add_argument("--momento", default="manuale", choices=["apertura", "sera", "manuale"])
    vg.add_argument("--soglie", action="store_true", help="stampa la soglia per titolo (B-020) senza controllare")
    vg.set_defaults(func=_cmd_veglia)
    dep = sub.add_parser("depositi", help="depositi SEC nuovi dei titoli sorvegliati, per il brief (B-248)")
    dep.set_defaults(func=_cmd_depositi)
    ss = sub.add_parser("sveglia-sec", help="8-K (1.01, 2.02, 5.02, 8.01) e 6-K nuovi di book e tesi (B-076)")
    ss.add_argument("--dal-pubblico", action="store_true",
                    help="legge i depositi raccolti dal repo pubblico desk-calcolo invece di chiedere alla SEC (B-101)")
    ss.set_defaults(func=_cmd_sveglia_sec)
    rn = sub.add_parser("revisore-numeri", help="numeri del brief senza fonte nel pacchetto o nei file citati (B-102)")
    rn.add_argument("brief", help="percorso del brief, es. brief/2026-12-18.md")
    rn.add_argument("--severo", action="store_true", help="esce con 1 se c'è almeno un numero senza fonte")
    rn.set_defaults(func=_cmd_revisore_numeri)
    dc = sub.add_parser("dossier-controlla",
                        help="conti, scenari, anno del multiplo, stop, fonti e date di un dossier, prima del critico")
    dc.add_argument("file", nargs="*", help="dossier in analisi/claude/")
    dc.add_argument("--attive", action="store_true", help="i dossier di tutte le tesi aperte, coi campi della tesi")
    dc.add_argument("--gravi", action="store_true", help="solo gli errori, non gli avvisi da guardare")
    dc.add_argument("--rigida", action="store_true", help="esce con 1 se c'è un errore (tesi del PM escluse)")
    dc.set_defaults(func=_cmd_dossier_controlla)
    sc = sub.add_parser("sec-correnti", help="8-K e 6-K di tutta la borsa dal feed EDGAR, per il repo pubblico (B-101)")
    sc.set_defaults(func=_cmd_sec_correnti)
    pm = sub.add_parser("pagella-macro", help="pagella delle idee macro di scenario, FX e materie, in R multipli (B-123)")
    pm.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    pm.set_defaults(func=_cmd_pagella_macro)
    dd = sub.add_parser("decisioni", help="diario delle decisioni del PM riletto alla data, per la pagella (B-117)")
    dd.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    dd.set_defaults(func=_cmd_decisioni)
    ts = sub.add_parser("tassi-scomposti", help="10 anni USA in reale e inflazione attesa, forma della curva 2-10 (B-121)")
    ts.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    ts.set_defaults(func=_cmd_tassi_scomposti)
    cm = sub.add_parser("cftc-mercati", help="posizionamento CFTC su indici, VIX, Treasury, dollaro e bitcoin (B-120)")
    cm.add_argument("--pubblica", action="store_true", help="nel repo pubblico: scarica dalla CFTC e salva il calcolo")
    cm.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    cm.set_defaults(func=_cmd_cftc_mercati)
    mp = sub.add_parser("mappa-mercati", help="mappa dei mercati: ~60 strumenti in sigma su 4 orizzonti (B-119)")
    mp.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    mp.set_defaults(func=_cmd_mappa_mercati)
    mm = sub.add_parser("mosse-macro", help="perché si è mosso il mercato: mosse in sigma ed eventi macro della data (B-118)")
    mm.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    mm.set_defaults(func=_cmd_mosse_macro)
    re_ = sub.add_parser("reazione-eventi", help="reazione storica a CPI, lavoro USA, Fed e BCE in sigma e mossa attesa (B-122)")
    re_.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    re_.set_defaults(func=_cmd_reazione_eventi)
    sc_ = sub.add_parser("scenari", help="cruscotto degli scenari macro del trimestre: soglie e stato dei segnali")
    sc_.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    sc_.set_defaults(func=_cmd_scenari)
    si = sub.add_parser("short-interest", help="short interest FINRA su book, tesi e watchlist USA (B-103)")
    si.add_argument("--pubblica", action="store_true",
                    help="nel repo pubblico: scarica il file FINRA intero in dati/finra/short_interest/")
    si.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    si.set_defaults(func=_cmd_short_interest)
    vsh = sub.add_parser("volume-short", help="nel repo pubblico: archivio del volume short giornaliero FINRA (B-142)")
    vsh.add_argument("--dal", default="2009-08-01", help="primo giorno (AAAA-MM-GG)")
    vsh.add_argument("--al", default=None, help="giorno escluso, oggi se manca")
    vsh.add_argument("--massimo", type=int, default=None, help="giorni cercati al più in questa corsa")
    vsh.add_argument("--paralleli", type=int, default=8, help="richieste insieme")
    vsh.set_defaults(func=_cmd_volume_short)
    sv = sub.add_parser("sveglie", help="eventi dei sensori tra un brief e l'altro (insider del book, Polymarket, semafori)")
    sv.add_argument("--momento", default="manuale", choices=["apertura", "sera", "manuale"])
    sv.set_defaults(func=_cmd_sveglie)
    ist = sub.add_parser("istantanea", help="opzioni, notizie e StockTwits prima dei conti; reazione il giorno dopo")
    ist.add_argument("--fase", choices=["pre", "dopo"], default="pre")
    ist.add_argument("--ticker", help="titoli che riportano, separati da virgola (altrimenti --auto)")
    ist.add_argument("--auto", action="store_true", help="i conti di oggi di book e tesi da dati/calendario/")
    ist.set_defaults(func=_cmd_istantanea)
    bcx = sub.add_parser("banche-centrali", help="BCE: probabilità Polymarket e reazione storica di banche europee ed euro")
    bcx.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/banche_centrali/")
    bcx.set_defaults(func=_cmd_banche_centrali)
    ss = sub.add_parser("storico-sensori", help="prova all'indietro di insider e ampiezza (dati/pagella/sensori_storico.md)")
    ss.add_argument("--vendite", action="store_true",
                    help="prova lunga delle vendite a grappolo sugli archivi trimestrali SEC (dati/pagella/vendite_insider.md)")
    ss.set_defaults(func=_cmd_storico_sensori)
    pa = sub.add_parser("paracadute", help="cali del Nasdaq ed euro/dollaro: il dollaro attutisce? (dati/pagella/paracadute_storico.md)")
    pa.add_argument("--soglia", type=float, default=10.0, help="calo minimo dal massimo, in %% (10)")
    pa.set_defaults(func=_cmd_paracadute)

    al = sub.add_parser("alternativi", help="sensori alternativi: insider SEC, flussi opzioni, quote Polymarket")
    al.add_argument("--solo", help="elenco separato da virgole: insider,opzioni,polymarket")
    al.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    al.set_defaults(func=_cmd_alternativi)
    se = sub.add_parser("sentiment", help="notizie e sentiment online: Yahoo, Google News, Reddit, StockTwits")
    se.add_argument("--solo", help="elenco separato da virgole: notizie,reddit,stocktwits")
    se.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    se.set_defaults(func=_cmd_sentiment)
    di = sub.add_parser("diluizione", help="small cap di book e tesi: azioni in circolazione, ATM e prospetti SEC (B-032)")
    di.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    di.set_defaults(func=_cmd_diluizione)
    ft = sub.add_parser("ftd", help="fail-to-deliver SEC su book, tesi e short del desk: picchi contro la media (B-105)")
    ft.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    ft.set_defaults(func=_cmd_ftd)
    tf = sub.add_parser("tredici-f", help="13F dei fondi grandi: entrate, uscite e variazioni su book e tesi (B-104)")
    tf.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    tf.set_defaults(func=_cmd_tredici_f)
    ca = sub.add_parser("cassa", help="cassa netta, impegni SEC, ATM e autonomia delle società censite (B-050)")
    ca.add_argument("ticker", nargs="?", help="stampa un solo titolo senza sovrascrivere il report completo")
    ca.add_argument("--scarica", action="store_true", help="aggiorna fondamentali e flussi trimestrali da Yahoo nelle Actions")
    ca.set_defaults(func=_cmd_cassa)
    lv = sub.add_parser("livelli", help="probabilità di toccare prima obiettivo o stop sulle chiusure (B-041)")
    lv.add_argument("ticker")
    lv.add_argument("--stop", type=float, required=True)
    lv.add_argument("--obiettivo", type=float, required=True)
    lv.add_argument("--scadenza", required=True, help="AAAA-MM-GG")
    lv.add_argument("--prezzo", type=float, help="riferimento d'ingresso (predefinito: ultima chiusura)")
    lv.add_argument("--spinta", type=float, default=0.0, help="deriva annua del log-prezzo, da dichiarare (0,10 = 10%%)")
    lv.add_argument("--costi-bps", type=float, default=10.0, help="costi per lato in punti base")
    lv.add_argument("--percorsi", type=int, default=20_000)
    lv.add_argument("--csv", help="chiusure da CSV (Date, Close) invece che da Yahoo")
    lv.add_argument("--coppia", help="secondo titolo, venduto allo scoperto: stop e obiettivo sull'indice (100 = oggi)")
    lv.add_argument("--beta", type=float, default=1.0, help="euro del secondo titolo per ogni euro del primo")
    lv.add_argument("--csv-dir", help="cartella con un CSV Date,Close per ticker (al posto di Yahoo)")
    lv.add_argument("--json", action="store_true")
    lv.set_defaults(func=_cmd_livelli)
    wa = sub.add_parser("warrant", help="muro dei warrant: azioni potenziali, fascia densa, allerte (B-042)")
    wa.add_argument("titoli", nargs="*", help="solo questi titoli (predefinito: tutti quelli del registro)")
    wa.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    wa.set_defaults(func=_cmd_warrant)
    te = sub.add_parser("tecnica", help="medie, RSI, ATR di tesi, book e watchlist; stop e obiettivi delle tesi fuori misura in ATR")
    te.add_argument("titoli", nargs="*", help="solo questi titoli (predefinito: tutti quelli con tesi aperta)")
    te.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    te.set_defaults(func=_cmd_tecnica)

    le = sub.add_parser("lente", help="lente sui settori (B-072): forza relativa, rotazione, ampiezza, dispersione")
    le.add_argument("--settore", help="un solo settore di config settori.elenco (predefinito: tutti)")
    le.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/settori/")
    le.set_defaults(func=_cmd_lente)
    lente = sub.add_parser("lente-salute", help="forza relativa in euro di ETF della salute e farmaceutiche europee")
    lente.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/settori/salute.md")
    lente.set_defaults(func=_cmd_lente_salute)
    semis = sub.add_parser("lente-semis", help="semiconduttori: forza relativa, memoria contro logica, ricavi TSMC")
    semis.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/settori/semis.md")
    semis.set_defaults(func=_cmd_lente_semis)
    mp = sub.add_parser("materie-prime", help="petrolio, gas, rame, oro, uranio: curve, scorte EIA, COT")
    mp.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/materie_prime/ultimo.md")
    mp.set_defaults(func=_cmd_materie_prime)
    lco = sub.add_parser("lettore-conti", help="B-320: che cosa è cambiato nel testo dei conti rispetto al trimestre prima")
    lco.add_argument("ticker", nargs="*", help="titoli USA letti dalla SEC (vuoto: book e tesi)")
    lco.add_argument("--trascrizioni", help="file con le trascrizioni di Fiscal.ai (codice in docs/LETTORE_CONTI.md)")
    lco.add_argument("--nuovo", help="comunicato già scaricato, come file oppure file=https://fonte")
    lco.add_argument("--prima", help="comunicato del trimestre prima, stesso formato")
    lco.add_argument("--anno-prima", help="comunicato dello stesso trimestre di un anno fa, per togliere la stagionalità")
    lco.add_argument("--data", help="data dei conti nuovi, AAAA-MM-GG")
    lco.add_argument("--data-prima")
    lco.add_argument("--data-anno-prima")
    lco.add_argument("--voto", type=int, choices=(-2, -1, 0, 1, 2), help="voto al testo, prima della seduta dopo e senza guardare il prezzo")
    lco.add_argument("--perche", help="motivo del voto, in una riga")
    lco.add_argument("--sorpresa", type=float, help="sorpresa sull'utile per azione, in per cento")
    lco.add_argument("--autore", default="claude")
    lco.add_argument("--misura", action="store_true", help="quanti voti ci sono e, quando bastano, che cosa dicono")
    lco.set_defaults(func=_cmd_lettore_conti)
    sta = sub.add_parser("setaccio", help="B-319: nomi usciti dal setaccio notturno USA ed Europa, per squadra")
    sta.add_argument("ticker", nargs="?", help="posto in classifica di un titolo (dati del venerdì)")
    sta.add_argument("--giorni", type=int, default=7, help="consegne degli ultimi N giorni")
    sta.add_argument("--verdetto", choices=["sì", "non ancora", "no"], help="registra il verdetto della squadra su un nome consegnato")
    sta.add_argument("--nota", help="percorso della nota che spiega il verdetto")
    sta.set_defaults(func=_cmd_setaccio)

    cp = sub.add_parser("coppie", help="B-084: coppie nello stesso settore, cointegrazione walk-forward")
    cp.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/coppie/ultimo.md")
    cp.add_argument("--csv-dir", help="cartella con un CSV Date,Close per ticker (al posto di Yahoo)")
    cp.set_defaults(func=_cmd_coppie)
    gu = sub.add_parser("guidance", help="B-108: guidance numerica dagli 8-K 2.02 del book e delle tesi (SEC)")
    gu.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/guidance/")
    gu.set_defaults(func=_cmd_guidance)
    ct = sub.add_parser("coda-tesi", help="B-110: tesi da rileggere dopo un 8-K 2.02 o 5.02 trovato dalla sveglia SEC")
    ct.add_argument("--prova", action="store_true", help="stampa senza scrivere dati/allerte/coda_tesi.md")
    ct.set_defaults(func=_cmd_coda_tesi)
    sc = sub.add_parser("scout", help="scout fuori dall'AI: quota AI del book, settori della settimana, distanza dei candidati")
    sc.add_argument("--prezzi", nargs="*", help="JSON di chiusure dei candidati ({nome: {data: chiusura}} o {data: chiusura})")
    sc.add_argument("--prova", action="store_true", help="non scrive dati/scout/")
    sc.set_defaults(func=_cmd_scout)
    ut = sub.add_parser("utili", help="reazione agli utili: mossa attesa dalle opzioni contro mossa reale (B-023)")
    ut.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    ut.set_defaults(func=_cmd_utili)

    ca = sub.add_parser("calendario", help="trimestrali di book, tesi e watchlist e dati macro della settimana")
    ca.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    ca.set_defaults(func=_cmd_calendario)
    cd = sub.add_parser("conti-date", help="date dei conti non confermate nei piani, contro il calendario automatico (B-246), e conti dentro tesi e trade (B-287)")
    cd.set_defaults(func=_cmd_conti_date)
    dsp = sub.add_parser("date-spostate", help="rinvii e anticipi dei conti fra le istantanee del calendario, da verificare (B-313)")
    dsp.add_argument("--giorni", type=int, default=30, help="quanti giorni indietro guardare (30)")
    dsp.set_defaults(func=_cmd_date_spostate)
    st = sub.add_parser("settimane", help="esercizi da 53 settimane: chiusure e confronti di crescita falsati (B-312)")
    st.add_argument("ticker", nargs="*", help="come in watchlist; senza, tutte le società in elenco")
    st.set_defaults(func=_cmd_settimane)
    sg = sub.add_parser("storico-guide", help="prima guida contro attese e risultato, anno per anno: quanto è prudente la società (B-315)")
    sg.add_argument("ticker", nargs="*", help="come in watchlist; senza, tutte e l'elenco dei piani senza storico")
    sg.set_defaults(func=_cmd_storico_guide)
    ug = sub.add_parser("utili-gonfiati", help="P/E bassi per utili che non vengono dalla gestione (B-288)")
    ug.set_defaults(func=_cmd_utili_gonfiati)
    vo = sub.add_parser("voci", help="voci del web: registro delle chiamate di autori esterni e loro pagella (B-036)")
    vo.add_argument("--solo", help="elenco separato da virgole: stocktwits,seekingalpha,broker,manuali")
    vo.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    vo.add_argument("--pagella", action="store_true", help="misura le chiamate a 5, 20 e 60 sedute (dati/pagella/voci.md)")
    vo.set_defaults(func=_cmd_voci)
    ps = sub.add_parser("pagella-sensori", help="quanto hanno indovinato i segnali dei sensori a 5 e 20 sedute")
    ps.set_defaults(func=_cmd_pagella_sensori)
    mc = sub.add_parser("macro", help="sensori macro da FRED: curva, credito, condizioni finanziarie, sorprese")
    mc.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    mc.set_defaults(func=_cmd_macro)
    tr = sub.add_parser("trimestrali", help="stime e revisioni, conti vicini, reazione storica; flussi e rotazione ETF")
    tr.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    tr.set_defaults(func=_cmd_trimestrali)
    am = sub.add_parser("ampiezza", help="ampiezza dell'S&P 500, correlazioni tra asset e dispersione (semaforo)")
    am.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/ampiezza/")
    am.set_defaults(func=_cmd_ampiezza)
    ap = sub.add_parser("apertura-macro", help="agente macro: tassi, curve, cambi, banche centrali in apertura del brief")
    ap.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/macro/")
    ap.set_defaults(func=_cmd_apertura_macro)
    fx = sub.add_parser("fx", help="agente FX: cambi contro euro, carry, posizionamento CFTC, idee e scenari")
    fx.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/fx/")
    fx.set_defaults(func=_cmd_fx)
    pz = sub.add_parser("prezzato", help="probabilità già nei prezzi (opzioni, o volatilità data a mano) di chiudere sotto un livello")
    pz.add_argument("ticker"); pz.add_argument("scadenza", help="AAAA-MM-GG"); pz.add_argument("livello", type=float)
    pz.add_argument("--prezzo", type=float, help="prezzo di oggi, quando manca la catena")
    pz.add_argument("--vol", type=float, help="volatilità annua in %%, con la fonte scritta nella nota")
    pz.add_argument("--carry", type=float, default=0.0, help="punti %% annui che alzano il termine (EURUSD: tasso USA meno euro)")
    pz.add_argument("--pendenza", type=float, default=0.0, help="punti di volatilità in più ogni +10%% di livello (S&P 500 a un anno: circa -3,5)")
    pz.set_defaults(func=_cmd_prezzato)
    sm = sub.add_parser("scenario-macro", help="attrezzi dell'analista di scenario macro: dimensiona, valida, elenco")
    sms = sm.add_subparsers(dest="azione", required=True)
    smd = sms.add_parser("dimensiona", help="unità sotto la perdita massima per idea, al cambio del giorno")
    smd.add_argument("ticker"); smd.add_argument("ingresso", type=float); smd.add_argument("stop", type=float)
    smv = sms.add_parser("valida", help="controlla uno o più file d'idea macro"); smv.add_argument("file", nargs="+")
    sms.add_parser("elenco", help="idee macro aperte con il loro esito nel campionato paper")
    sm.set_defaults(func=_cmd_scenario_macro)
    mt = sub.add_parser("materie", help="analista materie prime e tassi: oro, petrolio, rame, gas, curve, CFTC, idee")
    mt.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/materie/")
    mt.set_defaults(func=_cmd_materie)
    si = sub.add_parser("sintesi-sensori", help="un solo file per il brief: semafori e segnali di tutti i sensori")
    si.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/sensori/")
    si.set_defaults(func=_cmd_sintesi_sensori)
    cr = sub.add_parser("crypto", help="sensori crypto: funding e OI dei perpetui, hashprice dei miner, Fear & Greed")
    cr.add_argument("--prova", action="store_true", help="stampa senza scrivere in dati/")
    cr.set_defaults(func=_cmd_crypto)
    bk = sub.add_parser("backtest", help="esame di una strategia di idee/strategie/ (walk-forward, costi, DSR)")
    bk.add_argument("file"); bk.add_argument("--csv", help="storico locale (Date, Close) invece di Yahoo; per un universo, una cartella di <simbolo>.csv")
    bk.set_defaults(func=_cmd_backtest)

    cn = sub.add_parser("contributo-nucleo", help="la strategia aggiunge al nucleo 70/30 dopo le tasse? (CEO 22/12)")
    cn.add_argument("schede", nargs="*", help="nomi dei file in dati/backtest senza .json (vuoto: tutti)")
    cn.add_argument("--json", action="store_true")
    cn.add_argument("--scrivi", action="store_true", help="salva il contributo negli esiti di dati/backtest")
    cn.set_defaults(func=_cmd_contributo_nucleo)
    rb = sub.add_parser("robustezza", help="parametri vicini, sottoperiodi e costi doppi delle promosse; registro varianti")
    rb.add_argument("file", nargs="*", help="file di idee/strategie/ (vuoto = tutte le promosse in paper trading)")
    rb.add_argument("--csv", help="cartella di <simbolo>.csv invece di Yahoo")
    rb.set_defaults(func=_cmd_robustezza)

    se = sub.add_parser("selezione", help="bias di selezione: strategie scelte anno per anno contro quelle scelte oggi")
    se.add_argument("strategie", nargs="+", help="nomi (fine del nome del file) delle strategie scelte oggi")
    se.add_argument("--dal", type=int, default=2008, help="primo anno della scelta")
    se.add_argument("--da", help="data da cui misurare (es. 2020-03-13)")
    se.set_defaults(func=_cmd_selezione)

    st = sub.add_parser("storici", help="archivi storici per il backtest (insider SEC dal 2006) in dati/storici/")
    st.add_argument("quale", choices=["insider"])
    st.set_defaults(func=_cmd_storici)

    isg = sub.add_parser("idee-segnali", help="ingressi nuovi delle strategie promosse come idee di trade (B-172)")
    isg.add_argument("--scrivi", action="store_true", help="scrive i file in idee/trade/ (senza: solo l'elenco)")
    isg.set_defaults(func=_cmd_idee_segnali)
    pp = sub.add_parser("paper", help="paper trading delle strategie promosse (dati/paper/), mai ordini veri")
    pp.add_argument("--csv", help="cartella di <simbolo>.csv invece di Yahoo")
    pp.add_argument("--pagella", help="aggiunge la sezione alla pagella indicata")
    pp.add_argument("--oggi", help="data AAAA-MM-GG (prove)")
    pp.add_argument("--solo-trade", action="store_true",
                    help="solo la lega «trade del desk», in dati/paper/trade.* (ponte senza Actions, B-124)")
    pp.set_defaults(func=_cmd_paper)
    cop = sub.add_parser("copertura", help="quanto un candidato protegge una gamba del book, in euro e fuori campione")
    cop.add_argument("gamba", help="nome in config (copertura.gambe) o ticker del book separati da virgole")
    cop.add_argument("candidati", nargs="*", help="simboli da provare; senza, quelli della gamba in config")
    cop.add_argument("--solo-stampa", action="store_true", help="non scrive in dati/rischio/copertura/")
    cop.set_defaults(func=_cmd_copertura)

    rh = sub.add_parser("regole-hub", help="banco di prova delle regole tecniche di Hub (B-062)")
    rh.add_argument("--scrivi", action="store_true", help="scrive dati/banco/regole_hub.json")
    rh.set_defaults(func=_cmd_regole_hub)
    cc = sub.add_parser("chiusure-csv", help="chiusure del repo pubblico come <simbolo>.csv per desk paper --csv (B-124)")
    cc.add_argument("cartella")
    cc.set_defaults(func=_cmd_chiusure_csv)

    spb = sub.add_parser("simboli-pubblici", help="simboli di tesi, idee su carta e simulati che mancano dall'elenco "
                         "delle chiusure pubbliche (esce 1 se ne manca uno)")
    spb.add_argument("--cartella", help="clone di desk-calcolo (altrimenti il raw di GitHub)")
    spb.add_argument("--aggiungi", action="store_true", help="con --cartella: li aggiunge, senza togliere gli altri")
    spb.set_defaults(func=_cmd_simboli_pubblici)

    om = sub.add_parser("ordini-limite", help="B-177: ordini a limite dei simulati e quanto costa aspettare il ritracciamento")
    om.add_argument("--barre", help="barre.json locale (altrimenti il repo pubblico)")
    om.add_argument("--solo-ordini", action="store_true", help="senza lo studio sulle barre")
    om.add_argument("--scrivi", action="store_true", help="scrive dati/ordini_limite/")
    om.set_defaults(func=_cmd_ordini_limite)

    gr = sub.add_parser("guida-ricavi", help="B-206: consenso dei ricavi contro la guida delle società (dati/guida_ricavi/)")
    gr.add_argument("--sec", action="store_true", help="legge le guide dagli 8-K (rete SEC, solo Actions private)")
    gr.set_defaults(func=_cmd_guida_ricavi)

    sm = sub.add_parser("simulati", help="portafogli simulati gestiti dal desk (dati/portafogli_simulati/)")
    sm.add_argument("--valida", action="store_true", help="controlla i file, le aperture contro le lezioni e le revisioni mancanti")
    sm.add_argument("--pubblica", action="store_true",
                    help="prima aggiorna chiusure, massimi e minimi dal repo pubblico (sempre con DESK_FONTE=pubblica)")
    sm.add_argument("--tutte", action="store_true",
                    help="tutte le tesi con la stessa taglia, per autore e tipo, contro S&P 500 e caso; i rischi doppi; da dove viene il ritardo dei portafogli")
    sm.add_argument("--vaglio", action="store_true",
                    help="quali tesi long coprono costi e tasse e battono l'S&P 500, coi prezzi del repo pubblico")
    sm.add_argument("--oggi", help="data AAAA-MM-GG (prove)")
    sm.add_argument("--scarica", action="store_true", help="scarica le barre del giorno (apertura, massimo, minimo)")
    sm.set_defaults(func=_cmd_simulati)

    ri = sub.add_parser("rischio", help="VaR, Expected Shortfall, beta e scenari del book (dati/rischio/)")
    ri.add_argument("--scarica", action="store_true", help="scarica prima le chiusure (solo in Actions)")
    ri.set_defaults(func=_cmd_rischio)
    so = sub.add_parser("societa", help="fondamentali e prezzi di un anno delle società con tesi (solo in Actions)")
    so.add_argument("--oggi")
    so.set_defaults(func=_cmd_societa)
    co = sub.add_parser("contributi", help="chi ha fatto guadagnare o perdere il book nell'ultima settimana")
    co.add_argument("--oggi")
    co.set_defaults(func=_cmd_contributi)
    vb = sub.add_parser("verificabili", help="quali tesi si potevano davvero verificare, dalle fotografie del mattino (B-258)")
    vb.add_argument("--oggi")
    vb.set_defaults(func=_cmd_verificabili)
    mi = sub.add_parser("misure", help="a che punto è il desk sugli obiettivi del trimestre (dati/misure.json)")
    mi.add_argument("--oggi")
    mi.set_defaults(func=_cmd_misure)
    sa = sub.add_parser("salute", help="controlla che le automazioni abbiano prodotto i loro risultati")
    sa.add_argument("--oggi", help="data AAAA-MM-GG (per le prove)")
    sa.set_defaults(func=_cmd_salute)
    pf = sub.add_parser("pacchetto-fatto", help="fatto=si se il pacchetto dati di oggi c'è già (guardia del workflow)")
    pf.add_argument("--oggi", help="data AAAA-MM-GG (per le prove)")
    pf.set_defaults(func=_cmd_pacchetto_fatto)

    be = sub.add_parser("brief-email", help="brief in HTML per l'email con la plancia del cruscotto")
    be.add_argument("file", help="brief/AAAA-MM-GG.md")
    be.add_argument("-o", "--uscita", required=True, help="file HTML da scrivere")
    be.set_defaults(func=_cmd_brief_email)

    db = sub.add_parser("dibattito", help="controlla il dibattito toro/orso di un dossier (B-019)")
    db.add_argument("file", nargs="?", help="nota del dossier in analisi/claude/")
    db.add_argument("--pagella", action="store_true", help="riga della pagella: Brier prima e dopo (B-021)")
    db.set_defaults(func=_cmd_dibattito)

    h = sub.add_parser("html", help="converte un brief o una nota Markdown in HTML per l'email")
    h.add_argument("file"); h.add_argument("-o", "--uscita")
    h.set_defaults(func=_cmd_html)

    t = sub.add_parser("tesi", help="registro delle tesi")
    ts = t.add_subparsers(dest="azione", required=True)
    tl = ts.add_parser("lista"); tl.add_argument("--tutte", action="store_true")
    tm = ts.add_parser("mostra"); tm.add_argument("id")
    tn = ts.add_parser("nuova"); tn.add_argument("ticker"); tn.add_argument("titolo")
    tn.add_argument("--direzione", default="long", choices=[d.value for d in Direzione])
    tf = ts.add_parser("da-nota", help="crea una tesi in bozza dal blocco proposta_tesi di una nota")
    tf.add_argument("file")
    tf.add_argument("--ticker", help="il titolo da importare, se la nota ha più proposte (B-242)")
    tf.add_argument("--fonte", default="analista_azionario", help="es. scout per le idee dello scout fuori dall'AI")
    tf.add_argument("--csv", help="chiusure da CSV per la probabilità dei livelli (B-041b), invece di Yahoo")
    tf.add_argument("--senza-livelli", action="store_true", help="non calcolare la probabilità dei livelli")
    tf.add_argument("--rigida", action="store_true", help="non salvare se la probabilità viola la regola (f) (B-128)")
    to = ts.add_parser("nota"); to.add_argument("id"); to.add_argument("testo")
    to.add_argument("--prezzo", type=float)
    tt = ts.add_parser("stato"); tt.add_argument("id")
    tt.add_argument("stato", choices=[s.value for s in Stato]); tt.add_argument("--motivo")
    tt.add_argument("--deroga", help="attiva anche senza vantaggio sul caso, col motivo (solo se PM lo decide)")
    ts.add_parser("valida", help="controlla che tutti i file del registro siano validi")
    ts.add_parser("punteggi", help="chiude le previsioni verificabili e aggiorna la pagella")
    ts.add_parser("controlla", help="confronta le tesi con i prezzi di oggi (serve la rete)")
    tv = ts.add_parser("vantaggi", help="tesi long: vantaggio sul caso e sulla long cieca, valore atteso in euro")
    tv.add_argument("--scrivi", action="store_true", help="scrive il blocco `vantaggi` nelle tesi")
    tv.add_argument("--percorsi", type=int, default=20_000)
    tn = ts.add_parser("netto", help="tesi direzionali: valore atteso dopo tasse, costi e cambio contro il solo nucleo")
    tn.add_argument("--scrivi", action="store_true", help="scrive il blocco `netto` nelle tesi")
    tn.add_argument("--percorsi", type=int, default=8_000)
    ts.add_parser("deriva", help="tesi con il prezzo lontano dal riferimento o senza nota (B-079, dati/tesi_deriva/)")
    t.set_defaults(func=_cmd_tesi)
    return p


def main(argv: list[str] | None = None) -> int:
    args = costruisci_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verboso else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    config = carica_config()
    try:
        return args.func(args, config)
    except Exception as e:  # messaggi leggibili, senza traceback, per l'uso quotidiano
        if args.verboso:
            raise
        dove = getattr(e, "url", None) or getattr(e, "filename", None)  # HTTPError: quale indirizzo ha risposto male
        print(f"Errore: {e}" + (f" ({dove})" if isinstance(dove, str) and dove.startswith("http") else ""),
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
