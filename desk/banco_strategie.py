"""B-040. Una specifica riproducibile per ogni regola del motore.

Le varianti sono parametri candidati nella stessa prova. Un nuovo articolo
sulla stessa regola non deve moltiplicarne il peso nella graduatoria.
"""

from copy import copy
from dataclasses import dataclass
from datetime import time

import pandas as pd

from . import backtest as bt
from . import combinata as cb
from . import portafogli as pf
from .banco_segnali import AZIONI, TASSI

COSTI_PB = 10
FREQUENZE = ("ora", "giorno", "settimana")
# Regole che hanno senso solo su un paniere costruito apposta nella scheda (un ETF per ogni contratto CFTC): sul banco
# un mercato alla volta non hanno un confronto, quindi restano fuori dalla matrice. La stagionalità sceglie tra più
# simboli: su un mercato solo diventa un compra e tieni dopo 5 anni di storia.
SOLO_SCHEDE = {"momento_ampiezza", "pressione_copertura", "quota_short_settori", "stagionalita", "momento_curva", "pendenza_curva"}
REGOLE = tuple(sorted({*bt.REGOLE, *pf.REGOLE_MULTI, *("mix_" + x for x in cb.REGOLE)} - SOLO_SCHEDE))


def griglia(regola: str, barre: str) -> list[dict]:
    """Orizzonti in barre. Riduciamo le finestre lunghe sulle settimane."""
    sett = barre == "settimana"
    anno, media, mese = (52, 40, 4) if sett else (252, 200, 21)
    varianti = {
        "incrocio_medie": [dict(veloce=media // k, lenta=media) for k in (4, 8)],
        "sopra_media": [dict(finestra=n) for n in (media // 2, media)],
        "momento": [dict(finestra=n, salto=mese) for n in (anno // 2, anno)],
        "rottura": [dict(entrata=n, uscita=n // 2) for n in (20, 55)],
        "gap_ritorno": [dict(soglia=x) for x in (0.5, 1)],
        "tendenza": [dict(finestra=n, vol_finestra=3*mese) for n in (anno // 2, anno)],
        "coppia": [dict(finestra=n) for n in (30, 60)],
        "ritorno_breve": [dict(primi=1, finestra=n) for n in (3, 5)],
        "struttura_vix": [dict(soglia=x) for x in (0.9, 0.95)],
        "picco_vix": [dict(soglia=x) for x in (1.2, 1.4)],
        "rapporto_regime": [dict(media=n) for n in (media // 2, media)],
        "scambio_livello": [dict(soglia=x) for x in (20, 25)],
        "regime_macro": [dict(media=n) for n in (media // 2, media)],
        "premio_volatilita": [dict(soglia=x) for x in (0, 0.02)],
        "segnale_soglia": [dict(finestra=anno, entrata=x) for x in (1, 1.5)],
        "giorni_evento": [dict(prima=n) for n in (1, 2)],
        "prefestivi": [dict(sedute=n) for n in (1, 2)],
        "svolta_mese": [dict(dopo=n) for n in (2, 3)],
        "carry": [dict(primi=1, media=n) for n in (0, 100)],
        "deriva_utili": [dict(primi=1, soglia=x) for x in (0, 1)],
        "insider_grappolo": [dict(minimo=n) for n in (2, 3)],
        "mix_rischio_pari": [dict(vol_finestra=n, ribilancio=mese) for n in (30, 60)],
    }
    if regola in {"rsi_ritorno", "paniere_rsi"}:
        return [dict(filtro=media, entrata=x) for x in (10, 20)]
    if regola in {"momento_relativo", "momento_doppio"}:
        return [dict(finestra=n, salto=mese, primi=1, ribilancio=mese) for n in (anno // 2, anno)]
    return varianti.get(regola, [{}])


@dataclass
class Caso:
    regola: str
    mercato: str
    barre: str
    prezzi: pd.DataFrame
    parametri: list[dict]
    multi: pf.StrategiaMulti | None = None

    def __post_init__(self):
        indice = self.prezzi.index
        if indice.has_duplicates or not indice.is_monotonic_increasing:
            raise ValueError("barre non crescenti o duplicate")
        if self.barre == "ora" and not indice.normalize().has_duplicates:
            raise ValueError("mancano prezzi multipli per seduta")
        if self.regola == "overnight" and time(15, 30) not in indice.time:
            raise ValueError("manca la barra delle 15:30 di New York")

    def negoziabili(self) -> list[str]:
        return pf._negoziabili(self.prezzi) if self.multi else [self.mercato]

    def riferimento(self) -> pd.Series:
        # Come in esamina_multi. Il confronto non compra i segnali e
        # incassa gli stessi differenziali di tasso nel caso del carry.
        return pf._rendimenti_prezzi(self.prezzi)[self.negoziabili()].mean(axis=1)

    def obiettivi(self, p: dict) -> pd.DataFrame:
        """Pesi effettivi dalla barra successiva al segnale, come nel desk."""
        if self.multi:
            return pf._obiettivi(self.prezzi, self.multi, p)
        c = self.prezzi[self.mercato]
        if self.regola.startswith("mix_"):
            # Due componenti con parametri prefissati, nessuna scelta ex post.
            flussi, pesi = {}, {}
            for nome in ("rsi_ritorno", "sopra_media"):
                s = bt.Strategia(self.mercato, nome, costi_bps=COSTI_PB)
                flussi[nome], pesi[nome] = bt.rendimenti(c, s, griglia(nome, self.barre)[0])
            r = pd.DataFrame(flussi).dropna()
            w = cb.pesi(r, self.regola.removeprefix("mix_"), **p)
            # Un solo strumento. Compensiamo gli ordini opposti dei due filtri.
            return (pd.DataFrame(pesi) * w).sum(axis=1, min_count=2).to_frame(self.mercato)
        lato = "long_short" if self.regola == "gap_ritorno" else "long"
        s = bt.Strategia(self.mercato, self.regola, direzione=lato, costi_bps=COSTI_PB,
                         barre="ora" if self.barre == "ora" else "giorno")
        return bt.rendimenti(c, s, p)[1].to_frame(self.mercato)

    def simula(self, obiettivi: pd.DataFrame, costo: int) -> tuple[pd.Series, pd.DataFrame]:
        """Un'unica esecuzione dei pesi scelti, inclusi i cambi tra finestre."""
        if self.multi:
            s = copy(self.multi)  # conserva anche le aperture di overnight
            s.costi_bps = costo
            esito = pf._simula(self.prezzi, s, obiettivi.reindex(self.prezzi.index))
            # B-033 espone anche i lordi e la rotazione nella simulazione.
            if hasattr(esito, "netti"):
                return esito.netti, esito.pesi
            return esito[0], esito[2]
        p = obiettivi[self.mercato]
        lordo = self.prezzi[self.mercato].pct_change().reindex(p.index) * p
        rotazione = (p - p.shift(1).fillna(0)).abs()
        r = (lordo - rotazione * costo / 10_000).dropna()
        return r, obiettivi.loc[r.index]


def configura(regola: str, mercato: str, barre: str, prezzi: dict, aperture: dict) -> Caso:
    if regola in {"overnight", "gap_ritorno"} and (barre != "ora" or mercato in TASSI):
        raise ValueError("richiede barre orarie con chiusura di seduta")
    if barre != "giorno" and regola in {
        "svolta_mese", "prefestivi", "giorni_evento", "premio_volatilita",
        "deriva_utili", "insider_grappolo", "carry", "segnale_soglia", "picco_vix", "rapporto_regime",
    }:
        raise ValueError("regola o segnale giornaliero")
    if regola in {"deriva_utili", "insider_grappolo"} and mercato not in AZIONI:
        raise ValueError("servono singole azioni con depositi SEC")
    if regola == "carry" and mercato not in TASSI:
        raise ValueError("servono coppie di valute con tassi")
    if mercato not in prezzi:
        raise ValueError("storico del mercato assente")

    candidati = griglia(regola, barre)
    if regola not in pf.REGOLE_MULTI:
        return Caso(regola, mercato, barre, prezzi[mercato].to_frame(mercato), candidati)

    # Per le regole relative manteniamo fissi i riferimenti tra mercati.
    azioni = "SP500_TR" if mercato != "SP500_TR" else "MSCI_USA_SMALL_CAP"
    bond = "UST_7_10Y" if mercato != "UST_7_10Y" else "UST_1_3Y"
    tassi, extra, fissi = None, [], {}
    if regola in {"tendenza", "ritorno_breve", "momento_relativo", "momento_doppio",
                  "pesi_uguali", "paniere_rsi"}:
        extra = [azioni, bond]
        if regola == "momento_doppio":
            fissi = {"rifugio": bond}
    elif regola == "coppia":
        extra = [azioni]
    elif regola == "regime_macro":
        extra, fissi = [bond], {"rischio": mercato, "rifugio": bond}
    elif regola == "scambio_livello":
        extra, fissi = [bond, "^VIX"], {"sopra": bond, "sotto": mercato}
    elif regola == "struttura_vix":
        extra = ["^VIX", "^VIX3M"]
    elif regola == "picco_vix":
        extra = ["^VIX"]
    elif regola == "rapporto_regime":  # sul banco: mercato contro bond, regime dal rapporto S&P 500 / VIX
        extra, fissi = [bond, "yahoo:^GSPC", "yahoo:^VIX"], {"ciclici": mercato}
    elif regola == "premio_volatilita":
        extra = ["^VIX", "^GSPC"]
    elif regola == "segnale_soglia":
        extra = ["yahoo:^VIX"]
    elif regola == "giorni_evento":
        extra = ["riunioni:FOMC"]
    elif regola in {"deriva_utili", "insider_grappolo"}:
        fonte = "sue" if regola == "deriva_utili" else "insider"
        extra = [f"{fonte}:{mercato}"]
    elif regola == "carry":
        tassi = TASSI
        extra = [x for x in tassi if x != mercato] + sorted({y for pair in tassi.values() for y in pair})
    elif regola == "overnight" and mercato not in aperture:
        raise ValueError("aperture orarie assenti")

    storici = {mercato: prezzi[mercato]}
    for nome in extra:
        serie = prezzi.get(nome.removeprefix("yahoo:"))
        if serie is None:
            raise ValueError(f"manca {nome}")
        storici[nome] = serie
    c = pd.DataFrame(storici).dropna()
    if regola == "svolta_mese" and len(c):
        # L'ultimo giorno disponibile potrebbe essere a metà mese.
        c = c[c.index.to_period("M") < c.index[-1].to_period("M")]
    if len(c) < 2:
        raise ValueError("storici privi di barre comuni")
    lato = "long_short" if regola in {"coppia", "carry", "tendenza"} else "long"
    s = pf.StrategiaMulti(list(c), regola, direzione=lato, tassi=tassi,
                          barre="ora" if barre == "ora" else "giorno")
    if regola == "overnight":
        s.aperture = aperture[mercato].to_frame(mercato)
    return Caso(regola, mercato, barre, pf._marca(c, s), [p | fissi for p in candidati], s)
