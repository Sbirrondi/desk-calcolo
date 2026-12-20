"""Banco di prova B-040. Solo la fase prepara può usare la rete."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

from . import banco_dati as dati
from . import banco_salute
from . import banco_segnali as segnali
from .banco_prova import prova
from .banco_strategie import FREQUENZE, REGOLE, configura


def _scrivi(file: Path, dati: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(dati, ensure_ascii=False, allow_nan=False, sort_keys=True,
                               separators=(",", ":")) + "\n", encoding="utf-8")


def prepara(dest: Path, cache: Path, oggi: date, archivio=None, offline=False) -> None:
    manifest = dati.prepara(dest, cache, oggi, archivio=archivio, offline=offline)
    manifest["ausiliari"] = segnali.prepara(dest, cache, oggi, offline=offline)
    manifest["salute"] = banco_salute.prepara(dest, cache, oggi, offline)
    # Identifica insieme anche le serie Yahoo e i segnali, senza pubblicare i prezzi.
    digest = hashlib.sha256()
    for file in sorted(dest.glob("*.csv*")):
        digest.update(file.name.encode())
        digest.update(file.read_bytes())
    manifest["impronta"] = digest.hexdigest()
    _scrivi(dest / "manifest.json", manifest)
    print(manifest["origine"], len(manifest["mercati"]), "mercati in catalogo")
    if manifest.get("avviso"):
        print(manifest["avviso"])


def lotto(cartella: Path, parti: Path, barre: str) -> None:
    prezzi, aperture, info = dati.leggi(cartella, barre)
    # Spazio per dieci anni e il riscaldamento. Le ore gratuite coprono al più due anni.
    if barre != "ora":
        limite = 2800 if barre == "giorno" else 600
        prezzi = {k: v.tail(limite) for k, v in prezzi.items()}
    ausiliari = segnali.leggi(cartella)
    if barre == "giorno":
        prezzi.update(ausiliari)
    giornaliere = dati.leggi(cartella, "giorno")[0] if barre == "settimana" else {}

    celle = []
    for mercato in sorted(info["mercati"]):
        sedute = giornaliere[mercato].index if mercato in giornaliere else None
        for regola in REGOLE:
            cella = {"mercato": mercato, "strategia": regola, "barre": barre}
            try:
                caso = configura(regola, mercato, barre, prezzi, aperture)
                cella.update(prova(caso, dtb3=ausiliari.get("fred:DTB3"), sedute=sedute))
            except ValueError as exc:
                cella["motivo"] = str(exc)
            celle.append(cella)
    _scrivi(parti / f"{barre}.json", {"dati": info, "celle": celle})
    print(barre, sum("motivo" not in x for x in celle), "prove su", len(celle))


def raccogli(parti: Path, uscita: Path) -> None:
    from .banco_classifica import classifica, markdown

    dati, celle = None, []
    for barre in FREQUENZE:
        lotto = json.loads((parti / f"{barre}.json").read_text(encoding="utf-8"))
        if dati is None:
            dati = lotto["dati"]
        elif dati != lotto["dati"]:
            raise ValueError("lotti da esecuzioni diverse")
        previste = {(m, r, barre) for m in dati["mercati"] for r in REGOLE}
        presenti = {(x["mercato"], x["strategia"], x["barre"]) for x in lotto["celle"]}
        if presenti != previste or len(lotto["celle"]) != len(previste):
            raise ValueError(f"{barre} contiene celle mancanti, inattese o duplicate")
        celle.extend(lotto["celle"])
    if not any("stat" in x for x in celle):
        raise ValueError("nessuna prova riuscita, classifica non pubblicata")
    giorno = date.fromisoformat(dati["data"])
    report = classifica(dati, celle)
    report["salute"] = dati.pop("salute", [])
    _scrivi(uscita / f"{giorno}.json", report)
    (uscita / f"{giorno}.md").write_text(
        markdown(report) + banco_salute.markdown(report["salute"]), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    comandi = parser.add_subparsers(dest="fase", required=True)
    carica = comandi.add_parser("prepara")
    carica.add_argument("--data", type=date.fromisoformat, default=date.today())
    carica.add_argument("--cache", type=Path, default=Path("/tmp/cache-banco"))
    carica.add_argument("--offline", action="store_true")
    carica.add_argument("--archivio", type=Path)
    esegui = comandi.add_parser("prova")
    esegui.add_argument("--barre", choices=FREQUENZE, required=True)
    aggrega = comandi.add_parser("raccogli")
    aggrega.add_argument("--uscita", type=Path, default=Path("data/banco"))
    for fase in (carica, esegui):
        fase.add_argument("--input", type=Path, default=Path("/tmp/banco/input"))
    for fase in (esegui, aggrega):
        fase.add_argument("--parti", type=Path, default=Path("/tmp/banco/parti"))
    args = parser.parse_args()
    if args.fase == "prepara":
        prepara(args.input, args.cache, args.data, args.archivio, args.offline)
    elif args.fase == "prova":
        lotto(args.input, args.parti, args.barre)
    else:
        raccogli(args.parti, args.uscita)


if __name__ == "__main__":
    main()
