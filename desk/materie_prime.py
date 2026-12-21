"""B-074. Energia e materie prime: curve dei futures, scorte EIA, uranio.

Una lettura al mattino per il subagente `materie-prime`: per petrolio, gas, rame e oro la pendenza della curva
(contango o backwardation tra il primo contratto e quello a circa sei mesi), l'andamento a 20 e 60 sedute; per
l'uranio, che non ha future gratuiti, l'ETF URA. Scorte settimanali EIA di greggio e gas contro la media dei cinque
anni nella stessa settimana. Prezzi, tendenze e posizionamento CFTC sono in `desk materie` (thread FX e macro):
qui solo ciò che lì non c'è.
"""

import csv
import io
from datetime import date, datetime, timedelta

from .config import Config

# nome: (simbolo del primo contratto su Yahoo, radice del contratto, borsa, mesi quotati)
FUTURE = {
    "Petrolio WTI": ("CL=F", "CL", "NYM", "FGHJKMNQUVXZ"),
    "Gas naturale USA": ("NG=F", "NG", "NYM", "FGHJKMNQUVXZ"),
    "Rame": ("HG=F", "HG", "CMX", "HKNUZ"),
    "Oro": ("GC=F", "GC", "CMX", "GJMQVZ"),
}
ETF = {"Uranio (ETF URA)": "URA"}
CODICI_MESE = "FGHJKMNQUVXZ"
FINESTRE = (20, 60)
EIA = {
    "Greggio USA senza riserva strategica (migliaia di barili)":
        "https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls",
    "Gas in stoccaggio, 48 stati (miliardi di piedi cubi)":
        "https://www.eia.gov/dnav/ng/hist_xls/NW2_EPG0_SWO_R48_BCFw.xls",
}


def contratto_differito(radice: str, borsa: str, mesi: str, oggi: date, avanti: int = 6) -> tuple[str, date]:
    """Il primo contratto quotato almeno `avanti` mesi dopo oggi, es. CLN27.NYM."""
    anno, mese = oggi.year, oggi.month + avanti
    while True:
        anno += (mese - 1) // 12
        mese = (mese - 1) % 12 + 1
        codice = CODICI_MESE[mese - 1]
        if codice in mesi:
            return f"{radice}{codice}{anno % 100:02d}.{borsa}", date(anno, mese, 1)
        mese += 1


def simboli(oggi: date) -> list[str]:
    uscita = list(ETF.values())
    for primo, radice, borsa, mesi in FUTURE.values():
        uscita += [primo, contratto_differito(radice, borsa, mesi, oggi)[0]]
    return uscita


def _ultimo(serie: dict[date, float], prima_di: date) -> tuple[date, float] | None:
    giorni = [g for g in serie if g < prima_di and serie[g] and serie[g] > 0]
    return (max(giorni), serie[max(giorni)]) if giorni else None


def _variazioni(serie: dict[date, float], prima_di: date) -> dict[int, float | None]:
    valori = [serie[g] for g in sorted(serie) if g < prima_di and serie[g] and serie[g] > 0]
    return {n: valori[-1] / valori[-n - 1] - 1 if len(valori) > n else None for n in FINESTRE}


def curve(prezzi: dict[str, dict[date, float]], oggi: date) -> dict:
    uscita = {}
    for nome, (primo, radice, borsa, mesi) in FUTURE.items():
        differito, scadenza = contratto_differito(radice, borsa, mesi, oggi)
        a = _ultimo(prezzi.get(primo, {}), oggi)
        b = _ultimo(prezzi.get(differito, {}), oggi)
        voce = {"primo": primo, "differito": differito, "prezzo": a[1] if a else None, "al": a[0] if a else None,
                "variazioni": _variazioni(prezzi.get(primo, {}), oggi), "pendenza": None, "annua": None}
        if a and b and a[0] == b[0]:  # stessa seduta, altrimenti la pendenza mescola due giorni
            voce["pendenza"] = b[1] / a[1] - 1
            mesi_avanti = max((scadenza.year - oggi.year) * 12 + scadenza.month - oggi.month - 1, 1)
            voce["annua"] = voce["pendenza"] * 12 / mesi_avanti
        uscita[nome] = voce
    for nome, simbolo in ETF.items():
        a = _ultimo(prezzi.get(simbolo, {}), oggi)
        uscita[nome] = {"primo": simbolo, "differito": None, "prezzo": a[1] if a else None, "al": a[0] if a else None,
                        "variazioni": _variazioni(prezzi.get(simbolo, {}), oggi), "pendenza": None, "annua": None}
    return uscita


# ---------------------------------------------------------------------------
# Scorte EIA

def leggi_eia(dati: bytes) -> dict[date, float]:
    """Serie settimanale EIA: il foglio «Data 1» dell'.xls ufficiale, oppure un CSV data,valore."""
    serie: dict[date, float] = {}
    if dati[:4] == b"\xd0\xcf\x11\xe0":  # pragma: no cover - formato binario, solo nelle Actions
        import xlrd

        libro = xlrd.open_workbook(file_contents=dati)
        foglio = libro.sheet_by_name("Data 1")
        for r in range(foglio.nrows):
            cella, valore = foglio.cell(r, 0), foglio.cell(r, 1)
            if cella.ctype == xlrd.XL_CELL_DATE and isinstance(valore.value, float):
                giorno = xlrd.xldate_as_datetime(cella.value, libro.datemode).date()
                serie[giorno] = float(valore.value)
        return serie
    for riga in csv.reader(io.StringIO(dati.decode("utf-8-sig", errors="replace"))):
        if len(riga) < 2:
            continue
        for formato in ("%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y"):
            try:
                giorno = datetime.strptime(riga[0].strip(), formato).date()
                break
            except ValueError:
                giorno = None
        try:
            valore = float(riga[1].replace(",", ""))
        except ValueError:
            continue
        if giorno:
            serie[giorno] = valore
    return serie


def scorte(serie: dict[date, float], oggi: date) -> dict | None:
    """Ultimo dato, variazione sulla settimana e scarto dalla media dei 5 anni prima nella stessa settimana."""
    giorni = sorted(g for g in serie if g < oggi)
    if not giorni:
        return None
    ultimo = giorni[-1]
    storici = []
    for anni in range(1, 6):  # per ogni anno, il dato più vicino alla stessa data (entro 4 giorni)
        try:
            stessa = ultimo.replace(year=ultimo.year - anni)
        except ValueError:  # 29 febbraio
            stessa = ultimo.replace(year=ultimo.year - anni, day=28)
        vicini = [g for g in giorni if abs((g - stessa).days) <= 4]
        if vicini:
            storici.append(serie[min(vicini, key=lambda g: abs((g - stessa).days))])
    media = sum(storici) / len(storici) if len(storici) >= 3 else None
    return {"al": ultimo, "valore": serie[ultimo],
            "settimana": serie[ultimo] - serie[giorni[-2]] if len(giorni) > 1 else None,
            "media_5_anni": media, "scarto": serie[ultimo] / media - 1 if media else None}


# ---------------------------------------------------------------------------
# Uscita

def _p(x, formato="+.1%"):
    return "n.d." if x is None else format(x, formato).replace(",", "X").replace(".", ",").replace("X", ".")


def in_markdown(oggi: date, curve_: dict, scorte_: dict) -> str:
    righe = ["# Materie prime · curve, scorte e posizionamento", "", f"Elaborazione del {oggi}.", "",
             "## Prezzi e curve dei futures", "",
             "Pendenza: secondo contratto contro il primo. Negativa (backwardation) vuol dire offerta stretta oggi; "
             "positiva (contango) vuol dire mercato ben fornito, e chi tiene il future paga il rinnovo.", "",
             "| Materia | Prezzo | Seduta | 20 sedute | 60 sedute | Contratti | Pendenza | Annua |",
             "|---|---:|---|---:|---:|---|---:|---:|"]
    for nome, v in curve_.items():
        contratti = v["primo"] + (f" → {v['differito']}" if v["differito"] else "")
        righe.append(f"| {nome} | {_p(v['prezzo'], ',.2f')} | {v['al'] or 'n.d.'} | "
                     f"{_p(v['variazioni'][20])} | {_p(v['variazioni'][60])} | {contratti} | "
                     f"{_p(v['pendenza'])} | {_p(v['annua'])} |")
    righe += ["", "## Scorte settimanali EIA", "",
              "| Serie | Settimana | Livello | Sulla settimana | Media 5 anni | Scarto |", "|---|---|---:|---:|---:|---:|"]
    for nome, s in scorte_.items():
        if s is None:
            righe.append(f"| {nome} | n.d. | n.d. | n.d. | n.d. | n.d. |")
            continue
        righe.append(f"| {nome} | {s['al']} | {_p(s['valore'], ',.0f')} | {_p(s['settimana'], '+,.0f')} | "
                     f"{_p(s['media_5_anni'], ',.0f')} | {_p(s['scarto'])} |")
    righe += ["", "Scorte sotto la media dei cinque anni sostengono i prezzi; sopra la media li frenano. "
              "Il posizionamento degli speculatori è in `dati/materie/ultimo.md` (`desk materie`).", ""]
    righe += ["Fonti: Yahoo Finance (future e ETF), EIA (scorte settimanali). "
              "Dove manca un dato si legge n.d.", ""]
    return "\n".join(righe)


def scarica_prezzi(oggi: date) -> dict[str, dict[date, float]]:  # pragma: no cover - solo nelle Actions
    from .pagella_sensori import prezzi_yahoo

    return prezzi_yahoo(simboli(oggi), oggi - timedelta(days=120))


def scarica_eia() -> dict[str, bytes]:  # pragma: no cover - solo nelle Actions
    import requests

    uscita = {}
    for nome, url in EIA.items():
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0)"})
            r.raise_for_status()
            uscita[nome] = r.content
        except Exception:  # noqa: BLE001 - una fonte ferma non ferma la lettura
            continue
    return uscita


def esegui(config: Config, oggi: date | None = None, prezzi: dict | None = None, eia: dict | None = None,
           scrivi: bool = True) -> str:
    oggi = oggi or date.today()
    prezzi = scarica_prezzi(oggi) if prezzi is None else prezzi
    eia = scarica_eia() if eia is None else eia
    scorte_ = {nome: scorte(leggi_eia(eia[nome]), oggi) if nome in eia else None for nome in EIA}
    testo = in_markdown(oggi, curve(prezzi, oggi), scorte_)
    if scrivi:
        cartella = config.cartella_dati / "materie_prime"
        cartella.mkdir(parents=True, exist_ok=True)
        (cartella / "ultimo.md").write_text(testo, encoding="utf-8")
    return testo
