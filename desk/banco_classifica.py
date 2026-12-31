"""Una classifica per regola, senza selezionare il mercato migliore a posteriori."""

from collections import Counter, defaultdict
from statistics import mean, median

from .banco_prova import FINESTRE
from .banco_stat import deflazionato, sovradattamento
from .banco_strategie import COSTI_PB, FREQUENZE

SOGLIA_DSR = 0.95
LIMITE_CADUTA = -0.35
MIN_TRADE = 10
MIN_MERCATI = 3


def _sintesi(nome, gruppo):
    eseguite = [x for x in gruppo if "stat" in x]
    valide = [x for x in eseguite if x["dsr"] is not None
              and x["monte_carlo"]["trade"] >= MIN_TRADE
              and x["monte_carlo"]["drawdown_p05"] is not None]
    mercati = len({x["mercato"] for x in valide})
    riga = {"strategia": nome, "eseguite": len(eseguite), "valide": len(valide), "mercati": mercati}
    if mercati < MIN_MERCATI:
        motivo = ("nessuna prova applicabile con questi dati" if not eseguite else
                  f"meno di {MIN_MERCATI} mercati con DSR e almeno {MIN_TRADE} trade")
        return {**riga, "esito": "inconclusiva", "motivi": [motivo], "punteggio": None}

    # Ogni coppia mercato/frequenza contribuisce una volta. Si premia la
    # ripetibilità dei risultati, senza far pesare di più le storie lunghe.
    frequenze = {
        "batte_confronto": mean(x["annuo"] > x["annuo_pari_esposizione"] for x in valide),
        "regge_costi": mean(x["annuo_costi_doppi"] > 0 for x in valide),
        "dsr_alto": mean(x["dsr"] >= SOGLIA_DSR for x in valide),
        "rischio_contenuto": mean(x["monte_carlo"]["drawdown_p05"] >= LIMITE_CADUTA for x in valide),
        "finestre_positive": mean(mean(f["rendimento_oos"] > 0 for f in x["finestre"]) for x in valide),
    }
    motivi = []
    for criterio, descrizione in (
        ("regge_costi", "non guadagna a costi doppi"),
        ("batte_confronto", "non batte il passivo a pari esposizione"),
        ("rischio_contenuto", "drawdown simulato al 5° percentile peggiore di −35%"),
        ("finestre_positive", "finestre fuori campione in perdita o in pari"),
    ):
        if frequenze[criterio] <= .5:
            motivi.append(f"{descrizione} nel {1 - frequenze[criterio]:.0%} dei casi")
    esito = "da scartare" if motivi else "da verificare"
    if frequenze["dsr_alto"] < .5:
        motivi.append(f"DSR ≥ 95% solo nel {frequenze['dsr_alto']:.1%} dei casi")
    elif not motivi:
        esito = "solida"
    return {**riga, **frequenze, "motivi": motivi, "esito": esito,
            "punteggio": round(100 * mean(frequenze.values()), 2),
            "vantaggio_mediano": median(x["annuo"] - x["annuo_pari_esposizione"] for x in valide)}


def _confronto_tbill(gruppi, righe):
    """Corregge anche gli Sharpe delle varianti scartate, nella scala di DTB3."""
    prove = [sr for gruppo in gruppi.values() for x in gruppo
             for sr in (x.get("tbill") or {}).get("prove_sharpe", []) if sr is not None]
    confronto = {"prove_dsr": len(prove), "senza_storia": 0, "solide": 0, "confermate": 0,
                 "non_verificabili": 0, "regole": []}
    for riga in righe:
        nome = riga["strategia"]
        validi, coppie = [], []
        casi = [x for x in gruppi[nome] if "stat" in x]
        for x in casi:
            t = x.get("tbill")
            if t is None:
                continue
            t["dsr"] = deflazionato(t["stat"], prove, FINESTRE[x["barre"]][0])
            validi.append({"mercato": x["mercato"], **t})
            if x["dsr"] is not None and t["dsr"] is not None:
                coppie.append((x["dsr"], t["dsr"]))
        mancanti = len(casi) - len(validi)
        confronto["senza_storia"] += mancanti
        esito = _sintesi(nome, validi)
        solida = riga["esito"] == "solida"
        confronto["solide"] += int(solida)
        # La stessa qualifica richiede lo stesso campione. Una copertura
        # parziale non può migliorare il verdetto togliendo mercati difficili.
        if solida:
            if mancanti:
                confronto["non_verificabili"] += 1
            elif esito["esito"] == "solida":
                confronto["confermate"] += 1
        confronto["regole"].append({
            **esito, "senza_storia": mancanti, "coppie": len(coppie),
            "dsr_zero": median(a for a, _ in coppie) if coppie else None,
            "dsr_dtb3": median(b for _, b in coppie) if coppie else None,
        })
    return confronto


def _scelta_sul_passato(celle, barre="giorno"):
    """Per ogni mercato: chi sceglie la regola migliore del passato, dopo sta sopra o sotto la metà delle regole?

    Usa le finestre fuori campione già calcolate, in eccesso sul T-bill, sui periodi comuni a quasi tutte le regole.
    """
    mercati = defaultdict(dict)
    for x in celle:
        if x.get("barre") == barre and "stat" in x and x.get("tbill"):
            mercati[x["mercato"]][x["strategia"]] = {
                f["dal"]: t["rendimento_oos"] for f, t in zip(x["finestre"], x["tbill"]["finestre"]) if f.get("dal")}
    esiti = {}
    for mercato, regole in mercati.items():
        # Le poche regole con un calendario diverso escono, per non restringere i periodi di tutte le altre.
        presenze = Counter(d for v in regole.values() for d in v)
        comuni = sorted(d for d, n in presenze.items() if n >= .8 * len(regole))
        regole = [v for v in regole.values() if all(d in v for d in comuni)]
        esito = sovradattamento([[v[d] for v in regole] for d in comuni]) if comuni else None
        if esito:
            esiti[mercato] = esito
    if not esiti:
        return None
    pbo = [x["pbo"] for x in esiti.values()]
    return {"mercati": len(esiti), "pbo_mediana": median(pbo), "oltre_meta": mean(p > .5 for p in pbo),
            "in_perdita": mean(x["in_perdita"] for x in esiti.values()), "per_mercato": esiti}


def classifica(dati, celle):
    sharpe = [s for x in celle for s in x.get("prove_sharpe", []) if s is not None]
    gruppi = defaultdict(list)
    for x in celle:
        if "stat" in x:
            x["dsr"] = deflazionato(x["stat"], sharpe, FINESTRE[x["barre"]][0])
        gruppi[x["strategia"]].append(x)
    righe = [_sintesi(nome, gruppo) for nome, gruppo in gruppi.items()]
    ordine = ["solida", "da verificare", "da scartare", "inconclusiva"]
    righe.sort(key=lambda x: (ordine.index(x["esito"]), -(x["punteggio"] or 0),
                              -x.get("vantaggio_mediano", 0), x["strategia"]))
    top = [x["strategia"] for x in righe if x["esito"] != "inconclusiva"][:5]
    return {"data": dati["data"], "dati": dati, "costi_pb": COSTI_PB,
            "prove_dsr": len(sharpe), "finestre": FINESTRE,
            "classifica": righe, "prime_cinque": top, "celle": celle,
            "scelta_sul_passato": _scelta_sul_passato(celle),
            "tbill": _confronto_tbill(gruppi, righe)}


def _tabella_tbill(t):
    def pct(x):
        return "—" if x is None else f"{x:.2%}".replace(".", ",")

    righe = ["", "## Quante regole resistono ai T-bill?", "",
             f"Confermate **{t['confermate']} su {t['solide']}** solide a tasso zero. "
             f"Tra queste, {t['non_verificabili']} non verificabili sull'intero campione. "
             f"{t['senza_storia']} prove senza storia DTB3 sufficiente.", "",
             "Stessi parametri e costi. La cassa della strategia e del passivo incassa DTB3. "
             "DSR mediani sulle sole coppie stimabili. Vantaggio annuo mediano sul passivo "
             "a pari esposizione nei casi validi. Asterisco per copertura parziale.", "",
             "| Regola | DSR zero | DSR DTB3 | Coppie | Vantaggio | Senza tasso | Esito DTB3 |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for x in t["regole"]:
        esito = x["esito"] if x["eseguite"] else "n.d."
        parziale = "*" if x["senza_storia"] and x["eseguite"] else ""
        righe.append(f"| {x['strategia']} | {pct(x['dsr_zero'])} | {pct(x['dsr_dtb3'])} | "
                     f"{x['coppie']} | {pct(x.get('vantaggio_mediano'))} | {x['senza_storia']} | "
                     f"{esito}{parziale} |")
    return righe


def markdown(report):
    dati, celle = report["dati"], report["celle"]
    scarti = Counter(x["motivo"] for x in celle if "motivo" in x)
    simulate = sum(x.get("monte_carlo", {}).get("giri") == 1000 for x in celle)
    senza_dsr = sum(x.get("dsr") is None and "stat" in x for x in celle)
    righe = [f"# Banco di prova · {report['data']}", "",
             f"{len(celle) - sum(scarti.values())} prove su {len(celle)} incroci di "
             f"{len(report['classifica'])} regole e {len(dati['mercati'])} mercati alle tre frequenze.",
             f"Fonte principale **{dati['origine']}**. Correzione DSR su {report['prove_dsr']} varianti misurabili.",
             f"Monte Carlo completo in {simulate} prove. DSR non stimabile in {senza_dsr} prove eseguite.", ""]
    if dati.get("avviso"):
        righe += ["", "**Attenzione.** " + dati["avviso"]]
    for b in FREQUENZE:
        serie = [m[b] for m in dati["mercati"].values() if "errore" not in m[b]]
        n = sum(x["barre"] == b and "stat" in x for x in celle)
        righe.append(f"- {b.capitalize()} · {n} prove, {len(serie)} serie, "
                     f"{sum(bool(x.get('proxy')) for x in serie)} proxy.")
        if not n:
            righe.append("  **Copertura assente.** Questa frequenza manca dalla graduatoria.")
    righe += ["", "## Le cinque più solide nel confronto", "",
              "L'ordine segue prima l'esito, poi i punti e infine il vantaggio mediano sul passivo. "
              "Anche una delle prime cinque può fallire i controlli. "
              "«Da verificare» indica che manca la conferma statistica.", "",
              "| Regola | Esito | Punti / 100 | Casi | Batte il passivo | Guadagna a costi doppi | DSR ≥ 95% |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for x in report["classifica"]:
        if x["strategia"] in report["prime_cinque"]:
            righe.append(f"| {x['strategia']} | {x['esito']} | {x['punteggio']:.1f} | {x['valide']} | "
                         f"{x['batte_confronto']:.0%} | {x['regge_costi']:.0%} | {x['dsr_alto']:.1%} |")
    if len(report["prime_cinque"]) < 5:
        righe += ["", "Meno di cinque strategie hanno dati sufficienti per la classifica."]
    for stato, titolo in (("da scartare", "Da scartare"), ("inconclusiva", "Evidenza insufficiente")):
        righe += ["", f"## {titolo}", ""]
        casi = [x for x in report["classifica"] if x["esito"] == stato]
        for x in casi:
            righe.append(f"- **{x['strategia']}** · " + ". ".join(x["motivi"]) + ".")
        if not casi:
            righe.append("Nessuna.")
    s = report.get("scelta_sul_passato")
    if s:
        righe += ["", "## Scegliere la regola migliore del passato funziona?", "",
                  f"Su {s['mercati']} mercati, chi avesse scelto la regola migliore in metà della storia si sarebbe "
                  f"trovato nella metà peggiore delle regole nel {s['pbo_mediana']:.0%} dei casi (valore di mezzo; a caso "
                  f"sarebbe circa il 50%) e in perdita rispetto al T-bill nel {s['in_perdita']:.0%}. Nel "
                  f"{s['oltre_meta']:.0%} dei mercati la scelta è peggio del caso. Poche finestre annuali: la misura è "
                  "indicativa e vale per l'insieme, non per un mercato solo."]
    righe += _tabella_tbill(report["tbill"])
    righe += ["", "## Come leggere la prova", "",
              f"- Finestre mobili, con {COSTI_PB} e {2*COSTI_PB} pb per unità scambiata a scelte fisse. "
              "Compra e tieni sullo stesso titolo o paniere a pesi uguali, segnali esclusi, "
              "alla stessa esposizione lorda media. Liquidità a tasso zero nella classifica iniziale.",
              "- Seconda prova con [DTB3](https://fred.stlouisfed.org/series/DTB3) noto prima della seduta. "
              "Per settimana si compongono gli interessi delle sedute effettive. Sharpe, finestre positive "
              "e tenuta a costi doppi si misurano in eccesso sul tasso. Drawdown sul capitale totale.",
              "- Sui titoli monetari lo Sharpe può riflettere il rendimento della liquidità. "
              "Verificare sempre anche il vantaggio rispetto al passivo.",
              "- Almeno tre mercati con DSR e dieci trade per caso. Mille permutazioni di trade interi "
              "misurano il drawdown, con limite del 35% al 5° percentile. Per meno di due episodi "
              "o capitale azzerato il Monte Carlo resta indisponibile.",
              "- Punteggio medio di cinque quote, con uguale peso per ogni cella valida. Servono più del 50% "
              "di successi contro il passivo, a costi doppi, sul drawdown e nelle finestre OOS. "
              "Il quinto criterio richiede DSR ≥ 95% in almeno metà dei casi per la qualifica di solida.",
              "- Serie orarie brevi, serie ricostruite e proxy richiedono verifica. Dettagli per cella, "
              f"fonti e limiti nel [JSON]({report['data']}.json).",
              "", "## Incroci non eseguiti", ""]
    righe += [f"- {n} · {causa}" for causa, n in scarti.most_common()] or ["Nessuno."]
    return "\n".join(righe) + "\n"
