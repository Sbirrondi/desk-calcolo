"""Backtest fase 2 (B-006): strategie su più titoli insieme.

Il blocco ```backtest``` usa `universo:` al posto di `ticker:`:

    universo: [SPY, EFA, EEM, TLT, GLD, DBC]
    regola: momento_relativo        # vedi REGOLE_MULTI
    parametri: {finestra: 252, salto: 21, primi: 3, ribilancio: 21}
    prove: {primi: [2, 3]}          # griglia per la walk-forward, come per un titolo
    direzione: long                 # long | long_short
    costi_bps: 10                   # per ogni unità di peso scambiata, in punti base
    vol_obiettivo: 0.10             # facoltativo: scala l'esposizione verso questa volatilità annua
    leva_max: 1.0                   # tetto dell'esposizione lorda dopo la scala (1 = niente leva)
    barre: giorno                   # giorno | ora. Le finestre e i ribilanciamenti contano barre
    stop_pct: 5                     # facoltativo, chiusure rispetto al prezzo d'ingresso di ciascuna gamba
    sedute_max: 10                  # facoltativo, numero di barre in posizione, come in backtest.applica_uscite
    dal: 2007-01-01

Regole di casa:
- i simboli che iniziano con `^` (indici, es. ^VIX) e quelli con una fonte (`fred:<ID>`, `sue:<TICKER>`, vedi
  `desk/fonti_quant.py`) sono solo segnali: peso sempre zero, fuori dal confronto;
- si usano solo i giorni feriali (le cripto il weekend si sommano al lunedì), così l'anno resta di 252 giorni;
- la storia comincia quando tutti i simboli hanno un prezzo (vince il più giovane, ed è dichiarato);
- pesi calcolati sulla chiusura di t, tenuti da t+1. A ogni barra si paga il ritorno dai pesi effettivi
  ai pesi obiettivo, anche quando il segnale resta invariato;
- il confronto è a pesi uguali dei simboli negoziabili, ribilanciato a ogni barra senza costi;
- stesse soglie, walk-forward e Sharpe deflazionato di `desk/backtest.py`.
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field
from datetime import date, time
from pathlib import Path

import numpy as np
import pandas as pd

from . import backtest as bt
from . import liquidita

GIORNI = bt.GIORNI_ANNO


# ---------------------------------------------------------------- regole (prezzi -> pesi desiderati)

def _ogni(pesi: pd.DataFrame, ribilancio: int) -> pd.DataFrame:
    """Tiene i pesi fermi tra un ribilanciamento e l'altro (ogni `ribilancio` giorni dal primo valido)."""
    if ribilancio <= 1:
        return pesi
    validi = pesi.notna().all(axis=1).to_numpy()
    tieni = np.zeros(len(pesi), dtype=bool)
    if validi.any():
        primo = int(np.argmax(validi))
        tieni[primo::ribilancio] = True
    return pesi.where(pd.Series(tieni, index=pesi.index), np.nan).ffill()


def _negoziabili(c: pd.DataFrame) -> list[str]:
    """Simboli che si possono comprare: tutti tranne gli indici con ^, salvo quelli dichiarati in `negoziabili:`
    (indici usati come proxy di ricerca, es. ^PUT per la vendita di put: dichiarato nel verdetto)."""
    eccezioni = set(c.attrs.get("indici_negoziabili") or [])
    return [x for x in c.columns if (not str(x).startswith("^") and ":" not in str(x)) or x in eccezioni]


def _marca(c: pd.DataFrame, s) -> pd.DataFrame:
    c = c.copy(deep=False)
    c.attrs["indici_negoziabili"] = list(s.negoziabili or [])
    c.attrs["tassi"] = dict(getattr(s, "tassi", None) or {})
    return c


def momento_relativo(c: pd.DataFrame, finestra: int = 252, salto: int = 21, primi: int = 3,
                     ribilancio: int = 21) -> pd.DataFrame:
    """Momento cross-section (Jegadeesh e Titman; Asness, Moskowitz e Pedersen): compra i `primi` simboli con il
    rendimento migliore da t-finestra a t-salto, pesi uguali; in long_short vende i `primi` peggiori."""
    cols = _negoziabili(c)
    m = c[cols].shift(salto) / c[cols].shift(finestra) - 1
    rango = m.rank(axis=1, ascending=False)
    n = len(cols)
    k = max(1, min(int(primi), n // 2 if n > 1 else 1))
    lunghi = (rango <= k).astype(float) / k
    corti = (rango > n - k).astype(float) / k
    pesi = (lunghi - corti).where(m.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def bassa_volatilita(c: pd.DataFrame, finestra: int = 63, primi: int = 3, ribilancio: int = 21) -> pd.DataFrame:
    """Anomalia della bassa volatilità (Baker, Bradley e Wurgler 2011; Frazzini e Pedersen 2014): compra i `primi`
    simboli con la volatilità dei rendimenti giornalieri più bassa sulle ultime `finestra` sedute, pesi uguali."""
    cols = _negoziabili(c)
    vol = c[cols].pct_change(fill_method=None).rolling(finestra, min_periods=finestra).std()
    rango = vol.rank(axis=1, ascending=True, method="first")
    k = max(1, min(int(primi), len(cols)))
    pesi = ((rango <= k).astype(float) / k).where(vol.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def vicino_massimi(c: pd.DataFrame, finestra: int = 252, primi: int = 3, ribilancio: int = 21) -> pd.DataFrame:
    """Momento dei massimi a 52 settimane (George e Hwang 2004): compra i `primi` simboli con la chiusura più vicina
    al massimo delle ultime `finestra` sedute (rapporto prezzo / massimo), pesi uguali."""
    cols = _negoziabili(c)
    rapporto = c[cols] / c[cols].rolling(finestra, min_periods=finestra).max()
    rango = rapporto.rank(axis=1, ascending=False, method="first")
    k = max(1, min(int(primi), len(cols)))
    pesi = ((rango <= k).astype(float) / k).where(rapporto.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def momento_doppio(c: pd.DataFrame, finestra: int = 252, salto: int = 0, primi: int = 1, rifugio: str = "",
                   ribilancio: int = 21) -> pd.DataFrame:
    """Momento doppio (Antonacci): i `primi` migliori per momento relativo, ma solo se il loro rendimento supera
    quello del `rifugio` (titoli di Stato brevi); altrimenti quella quota va nel rifugio."""
    cols = [x for x in _negoziabili(c) if x != rifugio]
    if rifugio not in c.columns:
        raise ValueError("momento_doppio: il rifugio deve essere nell'universo")
    tutti = c.shift(salto) / c.shift(finestra) - 1
    m, mr = tutti[cols], tutti[rifugio]
    rango = m.rank(axis=1, ascending=False)
    k = max(1, min(int(primi), len(cols)))
    scelti = (rango <= k) & m.gt(mr, axis=0)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = scelti.astype(float) / k
    pesi[rifugio] = 1 - pesi[cols].sum(axis=1)
    pesi = pesi.where(m.notna().all(axis=1) & mr.notna(), np.nan)
    return _ogni(pesi, ribilancio)


def tendenza(c: pd.DataFrame, finestra: int = 252, vol_finestra: int = 60, ribilancio: int = 5,
             media: int = 0) -> pd.DataFrame:
    """Trend following diversificato (Moskowitz, Ooi e Pedersen; Hurst, Ooi e Pedersen): ogni simbolo lungo se il
    suo rendimento a `finestra` giorni è positivo (o, con `media` > 0, se il prezzo è sopra la media a `media`
    giorni), corto se negativo; pesi in proporzione inversa alla volatilità, esposizione lorda 1."""
    cols = _negoziabili(c)
    px = c[cols]
    if media:
        segno = np.sign(px - px.rolling(media, min_periods=media).mean()).where(px.rolling(media).mean().notna())
    else:
        segno = np.sign(px / px.shift(finestra) - 1)
    vol = px.pct_change().rolling(vol_finestra, min_periods=vol_finestra).std()
    inv = (1 / vol).replace([np.inf, -np.inf], np.nan)
    grezzi = segno * inv
    lordo = inv.sum(axis=1)
    pesi = grezzi.div(lordo, axis=0).where(segno.notna().all(axis=1) & vol.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def coppia(c: pd.DataFrame, finestra: int = 60, entrata: float = 2.0, uscita: float = 0.5,
           arresto: float = 4.0) -> pd.DataFrame:
    """Pairs trading (Gatev, Goetzmann e Rouwenhorst; Vidyamurthy): spread = log A - beta·log B con beta
    stimato su `finestra` giorni; vende lo spread quando lo z-score supera `entrata`, lo compra sotto -`entrata`,
    chiude quando lo z-score rientra oltre ±`uscita` (anche se scavalca lo zero) o supera ±`arresto` (rottura della relazione). Pesi lordi 1."""
    cols = _negoziabili(c)
    if len(cols) != 2:
        raise ValueError("coppia: servono esattamente due simboli negoziabili")
    a, b = np.log(c[cols[0]]), np.log(c[cols[1]])
    cov, var_a, var_b = a.rolling(finestra).cov(b), a.rolling(finestra).var(), b.rolling(finestra).var()
    beta = cov / var_b
    # lo spread della finestra si misura con il beta di oggi (non con quelli passati: il livello dei log-prezzi
    # moltiplicherebbe il rumore del beta): media a - beta·media b, varianza var a + beta²·var b - 2·beta·cov
    centro = a.rolling(finestra).mean() - beta * b.rolling(finestra).mean()
    dev = np.sqrt((var_a + beta ** 2 * var_b - 2 * beta * cov).clip(lower=0))
    z = (a - beta * b - centro) / dev.replace(0, np.nan)
    stato, righe = 0.0, []
    for zz, be in zip(z.to_numpy(), beta.to_numpy()):
        if not (math.isfinite(zz) and math.isfinite(be)):
            righe.append((np.nan, np.nan))
            continue
        if stato == 0:
            if zz > entrata:
                stato = -1.0
            elif zz < -entrata:
                stato = 1.0
        elif stato == 1 and (zz > -uscita or zz < -arresto):
            stato = 0.0
        elif stato == -1 and (zz < uscita or zz > arresto):
            stato = 0.0
        lordo = 1 + abs(be)
        righe.append((stato / lordo, -stato * be / lordo))
    pesi = pd.DataFrame(righe, index=c.index, columns=cols)
    return pesi.reindex(columns=c.columns, fill_value=0.0)


def svolta_mese(c: pd.DataFrame, prima: int = 1, dopo: int = 3) -> pd.DataFrame:
    """Effetto di inizio mese (Ariel; Lakonishok e Smidt; McConnell e Xu): lungo, a pesi uguali, dagli ultimi
    `prima` giorni del mese ai primi `dopo` del mese seguente; liquido nel resto del mese. I pesi si fissano sulla
    chiusura del giorno prima, come sempre."""
    cols = _negoziabili(c)
    idx = c.index
    mese = pd.Series(idx.to_period("M"), index=idx)
    pos_mese = mese.groupby(mese).cumcount()  # 0 = primo giorno del mese
    dal_fondo = mese.groupby(mese).cumcount(ascending=False)  # 0 = ultimo giorno
    # il peso di domani (giorno t+1) si decide oggi: guardiamo la posizione di t+1 nel mese
    domani_inizio = pos_mese.shift(-1)
    domani_fine = dal_fondo.shift(-1)
    attivo = (domani_inizio < dopo) | (domani_fine < prima)
    # l'ultimo giorno della serie non conosce il domani: usa il calendario dei giorni feriali
    attivo.iloc[-1] = False
    pesi = pd.DataFrame(0.0, index=idx, columns=c.columns)
    pesi[cols] = np.outer(attivo.astype(float).to_numpy(), np.ones(len(cols))) / len(cols)
    return pesi


def struttura_vix(c: pd.DataFrame, soglia: float = 0.95, uscita: float = 1.0, media: int = 0) -> pd.DataFrame:
    """Premio per il rischio di volatilità con il filtro della struttura a termine: universo [ETF corto di
    volatilità, ^VIX, ^VIX3M]. Lungo l'ETF quando VIX/VIX3M è sotto `soglia` (contango), esce sopra `uscita`
    (backwardation, stress). Con `media` > 0 il rapporto si liscia su `media` giorni."""
    cols = _negoziabili(c)
    if len(cols) != 1 or "^VIX" not in c.columns or "^VIX3M" not in c.columns:
        raise ValueError("struttura_vix: universo [ETF, ^VIX, ^VIX3M]")
    rapporto = c["^VIX"] / c["^VIX3M"]
    if media:
        rapporto = rapporto.rolling(media).mean()
    stato, fuori = 0.0, []
    for x in rapporto.to_numpy():
        if not math.isfinite(x):
            fuori.append(np.nan)
            continue
        if stato == 0 and x < soglia:
            stato = 1.0
        elif stato == 1 and x > uscita:
            stato = 0.0
        fuori.append(stato)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols[0]] = fuori
    return pesi.where(rapporto.notna(), np.nan)


def paniere_rsi(c: pd.DataFrame, periodo: int = 2, entrata: float = 10, uscita: float = 70,
                filtro: int = 200) -> pd.DataFrame:
    """Ritorno alla media di breve (RSI di Connors) su un paniere: ogni simbolo ha una quota fissa 1/N del capitale
    e la usa quando la sua regola `rsi_ritorno` è attiva; il resto sta in liquidità. Diversifica i segnali, che sui
    singoli indici arrivano solo il 13-16% del tempo."""
    cols = _negoziabili(c)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    for x in cols:
        pesi[x] = bt.rsi_ritorno(c[x], periodo=periodo, entrata=entrata, uscita=uscita, filtro=filtro) / len(cols)
    return pesi


def carry(c: pd.DataFrame, primi: int = 2, ribilancio: int = 21, media: int = 0, vix_max: float = 0.0
          ) -> pd.DataFrame:
    """Carry (Lustig e Verdelhan; Koijen, Moskowitz, Pedersen e Vrugt 2018): lungo i `primi` simboli con il
    differenziale di tasso più alto (campo `tassi:` del blocco: simbolo → [tasso lato lungo, tasso lato corto]),
    corto i `primi` con il più basso in long_short. Con `media` > 0 si escludono dai lunghi i simboli sotto la loro
    media a `media` giorni (carry con filtro di tendenza)."""
    tassi = c.attrs.get("tassi") or {}
    cols = [x for x in _negoziabili(c) if x in tassi]
    if len(cols) < 2:
        raise ValueError("carry: servono almeno due simboli con i tassi nel campo `tassi:`")
    diff = pd.DataFrame({x: c[tassi[x][0]] - c[tassi[x][1]] for x in cols})
    rango = diff.rank(axis=1, ascending=False)
    n = len(cols)
    k = max(1, min(int(primi), n // 2))
    lunghi = (rango <= k).astype(float)
    if media:
        sopra = (c[cols] > c[cols].rolling(media, min_periods=media).mean()).astype(float)
        lunghi = lunghi * sopra
    pesi = (lunghi / k - (rango > n - k).astype(float) / k).where(diff.notna().all(axis=1), np.nan)
    pesi = _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)
    if vix_max:
        if "^VIX" not in c.columns:
            raise ValueError("carry: con vix_max serve ^VIX nell'universo")
        pesi = pesi.mul((c["^VIX"] <= vix_max).astype(float), axis=0).where(c["^VIX"].notna(), np.nan)
    return pesi


def deriva_utili(c: pd.DataFrame, primi: int = 5, ribilancio: int = 5, soglia: float = 0.0, fonte: str = "sue"
                 ) -> pd.DataFrame:
    """Post-earnings announcement drift (Ball e Brown 1968; Bernard e Thomas 1989): compra, a pesi uguali, i `primi`
    titoli con la sorpresa degli utili (colonna `<fonte>:<TICKER>`: `sue` dai bilanci SEC, `ear` dalla reazione del
    prezzo) più alta e almeno `soglia`; in long_short vende i `primi` con la più bassa. Senza sorprese recenti abbastanza
    forti resta in liquidità. Con `fonte` = "sue+ear" (doppia sorpresa, Brandt, Kishore, Santa-Clara e Venkatachalam
    2008) un titolo conta per la più debole delle due sorprese: si compra solo se conti e prezzo sono d'accordo."""
    fonti = fonte.split("+")
    cols = [x for x in _negoziabili(c) if all(f"{f}:{x}" in c.columns for f in fonti)]
    if not cols:
        raise ValueError(f"deriva_utili: servono colonne {fonte}:<TICKER> per i titoli dell'universo")
    serie = [pd.DataFrame({x: c[f"{f}:{x}"] for x in cols}) for f in fonti]
    s_alto, s_basso = serie[0], serie[0]
    for altra in serie[1:]:  # np.minimum e np.maximum lasciano NaN se manca una delle due sorprese
        s_alto, s_basso = np.minimum(s_alto, altra), np.maximum(s_basso, altra)
    k = max(1, min(int(primi), len(cols)))
    alto = s_alto.rank(axis=1, ascending=False, method="first")
    basso = s_basso.rank(axis=1, ascending=True, method="first")
    lunghi = ((alto <= k) & (s_alto > soglia)).astype(float) / k
    corti = ((basso <= k) & (s_basso < -soglia)).astype(float) / k
    pesi = (lunghi - corti).where(s_alto.notna().all(axis=1) & s_basso.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def pesi_uguali(c: pd.DataFrame) -> pd.DataFrame:
    cols = _negoziabili(c)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = 1 / len(cols)
    return pesi


def overnight(c: pd.DataFrame) -> pd.DataFrame:
    """Azioni USA, barre Yahoo etichettate all'inizio dell'intervallo in ora di New York.

    Entrata alla chiusura della barra delle 15:30, uscita all'apertura successiva.
    L'orario è predeterminato. Nelle sedute abbreviate manca la barra d'ingresso.
    """
    return pesi_uguali(c).mul(c.index.time == time(15, 30), axis=0)


def settimana_scadenza(c: pd.DataFrame, sedute: int = 5) -> pd.DataFrame:
    """Settimana delle scadenze mensili delle opzioni (Stivers e Sun 2013): tutti i negoziabili a pesi uguali nelle
    ultime `sedute` sedute che finiscono con il terzo venerdì del mese (compreso); fuori il resto del mese. Il
    calendario è noto in anticipo: nessun look-ahead. Se il terzo venerdì è festivo conta la seduta precedente."""
    cols = _negoziabili(c)
    idx = pd.DatetimeIndex(c.index)
    dentro = np.zeros(len(idx), dtype=bool)
    mesi = pd.Series(idx.to_period("M"), index=idx)
    for mese, giorni in mesi.groupby(mesi).groups.items():
        primo = mese.to_timestamp()
        terzo_venerdi = primo + pd.offsets.Week(weekday=4) * 3 if primo.weekday() != 4 else \
            primo + pd.offsets.Week(weekday=4) * 2
        sedute_mese = pd.DatetimeIndex(giorni)
        fino = sedute_mese[sedute_mese.normalize() <= terzo_venerdi.normalize()]
        if len(fino) == 0:
            continue
        scelti = fino[-int(sedute):]
        dentro |= idx.isin(scelti)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(dentro.astype(float), np.ones(len(cols))) / len(cols)
    return pesi


def calendario(c: pd.DataFrame, inizio: str = "12-15", fine: str = "01-31") -> pd.DataFrame:
    """Stagionalità di calendario: tutti i simboli negoziabili a pesi uguali tra il giorno `inizio` e il giorno
    `fine` (formato MM-GG; la finestra può scavalcare l'anno, es. 12-15 → 01-31 per l'effetto di fine anno), fuori
    il resto dell'anno. Il segnale è noto in anticipo: nessun look-ahead."""
    cols = _negoziabili(c)
    md = pd.Series(c.index.strftime("%m-%d"), index=c.index)
    dentro = (md >= inizio) & (md <= fine) if inizio <= fine else (md >= inizio) | (md <= fine)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(dentro.to_numpy(float), np.ones(len(cols))) / len(cols)
    return pesi.where(c[cols].notna().all(axis=1), np.nan)


def premio_volatilita(c: pd.DataFrame, finestra: int = 20, soglia: float = 0.0, media: int = 0) -> pd.DataFrame:
    """Volatilità implicita contro realizzata: universo [negoziabili, ^VIX, indice ^ (es. ^GSPC)]. Premio = VIX/100
    meno la volatilità realizzata annua dell'indice su `finestra` giorni. Lunghi i negoziabili a pesi uguali quando il
    premio supera `soglia` (punti di volatilità, es. 0,02 = 2 punti), fuori quando l'implicita non paga più il rischio.
    Con `media` > 0 il premio si liscia su `media` giorni."""
    cols = _negoziabili(c)
    indici = [x for x in c.columns if str(x).startswith("^") and x != "^VIX" and x not in cols]
    if "^VIX" not in c.columns or len(indici) != 1 or not cols:
        raise ValueError("premio_volatilita: universo [negoziabili, ^VIX, un indice con ^]")
    rv = np.log(c[indici[0]]).diff().rolling(finestra, min_periods=finestra).std() * math.sqrt(252)
    premio = c["^VIX"] / 100 - rv
    if media:
        premio = premio.rolling(media, min_periods=media).mean()
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer((premio > soglia).to_numpy(float), np.ones(len(cols))) / len(cols)
    return pesi.where(premio.notna(), np.nan)


def regime_macro(c: pd.DataFrame, rischio: str = "", rifugio: str = "", finestra: int = 252, media: int = 200,
                 soglia: float = 0.5) -> pd.DataFrame:
    """Regime guidato da un punteggio, in stile cockpit ma ricostruibile nel passato con dati gratuiti: per ogni
    segnale FRED di tensione (simboli `fred:`, più alto = più tensione, es. NFCI, STLFSI4) un punto se è sotto la sua
    media a `finestra` giorni; con `media` > 0 un punto se `rischio` è sopra la sua media a `media` giorni. Se la quota
    di punti è ≥ `soglia` tutto su `rischio`, altrimenti tutto su `rifugio`."""
    segnali = [x for x in c.columns if str(x).startswith("fred:")]
    if rischio not in c.columns or rifugio not in c.columns or not (segnali or media):
        raise ValueError("regime_macro: servono `rischio`, `rifugio` e almeno un segnale fred: o la `media`")
    punti = [(c[x] < c[x].rolling(finestra, min_periods=finestra // 2).mean()).astype(float)
             .where(c[x].rolling(finestra, min_periods=finestra // 2).mean().notna()) for x in segnali]
    if media:
        mm = c[rischio].rolling(media, min_periods=media).mean()
        punti.append((c[rischio] > mm).astype(float).where(mm.notna()))
    quota = pd.concat(punti, axis=1).mean(axis=1, skipna=False)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[rischio] = (quota >= soglia).astype(float)
    pesi[rifugio] = 1 - pesi[rischio]
    return pesi.where(quota.notna(), np.nan)


def segnale_soglia(c: pd.DataFrame, media: int = 10, finestra: int = 252, entrata: float = 1.0,
                   uscita: float = 0.0, verso: int = 1) -> pd.DataFrame:
    """Un segnale di sentiment o di flusso (un simbolo con `:`, es. cboe:equitypc, aaii:spread, insider:MERCATO)
    lisciato su `media` giorni e standardizzato sulla sua storia di `finestra` giorni (z). Con `verso` 1 si entra nei
    negoziabili (pesi uguali) quando z supera `entrata` e si esce quando scende sotto `uscita`; con `verso` -1 si
    guarda -z (es. contrarian sullo spread AAII: si compra quando i ribassisti abbondano)."""
    cols = _negoziabili(c)
    segnali = [x for x in c.columns if ":" in str(x)]
    if len(segnali) != 1 or not cols:
        raise ValueError("segnale_soglia: universo [negoziabili, un segnale con :]")
    x = c[segnali[0]].rolling(media, min_periods=media).mean()
    z = (x - x.rolling(finestra, min_periods=finestra // 2).mean()) / x.rolling(finestra, min_periods=finestra // 2).std()
    z = z * (1 if int(verso) >= 0 else -1)
    stato, fuori = 0.0, []
    for v in z.to_numpy():
        if not math.isfinite(v):
            fuori.append(np.nan)
            continue
        if stato == 0 and v > entrata:
            stato = 1.0
        elif stato == 1 and v < uscita:
            stato = 0.0
        fuori.append(stato)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(np.nan_to_num(fuori), np.ones(len(cols))) / len(cols)
    return pesi.where(z.notna(), np.nan)


def insider_grappolo(c: pd.DataFrame, minimo: int = 2, tenuta: int = 63, fonte: str = "insider") -> pd.DataFrame:
    """Acquisti a grappolo degli insider (Cohen, Malloy e Pomorski 2012; Alldredge e Blank 2019): per ogni titolo
    negoziabile X con la serie `insider:X` nell'universo, lungo per `tenuta` sedute dopo un giorno in cui almeno
    `minimo` insider diversi hanno comprato sul mercato nei 30 giorni prima; pesi uguali tra i titoli scelti,
    liquidità se nessuno. `fonte` = insideropp per contare solo gli acquisti opportunistici."""
    cols = [x for x in _negoziabili(c) if f"{fonte}:{x}" in c.columns]
    if not cols:
        raise ValueError("insider_grappolo: servono i titoli e le loro serie insider:<TICKER>")
    scatto = pd.DataFrame({x: (c[f"{fonte}:{x}"] >= minimo).astype(float) for x in cols})
    tenuti = scatto.rolling(int(tenuta), min_periods=1).max()
    n = tenuti.sum(axis=1)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = tenuti.div(n.where(n > 0), axis=0).fillna(0)
    return pesi


def scambio_livello(c: pd.DataFrame, segnale: str = "^VIX", soglia: float = 20.0, sopra: str = "",
                    sotto: str = "", media: int = 0) -> pd.DataFrame:
    """Tutto su `sopra` quando `segnale` (es. ^VIX, lisciato su `media` giorni se > 0) è sopra `soglia`, tutto su
    `sotto` altrimenti. Es. covered call (^BXM) quando la volatilità implicita è ricca, azioni (SPY) quando è povera."""
    if segnale not in c.columns or sopra not in c.columns or sotto not in c.columns:
        raise ValueError("scambio_livello: `segnale`, `sopra` e `sotto` devono essere nell'universo")
    x = c[segnale].rolling(media, min_periods=media).mean() if media else c[segnale]
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[sopra] = (x > soglia).astype(float)
    pesi[sotto] = 1 - pesi[sopra]
    return pesi.where(x.notna(), np.nan)


def ritorno_breve(c: pd.DataFrame, finestra: int = 5, primi: int = 5, ribilancio: int = 5, media: int = 0
                  ) -> pd.DataFrame:
    """Ritorno di breve cross-section (Jegadeesh 1990; Lehmann 1990): compra i `primi` titoli peggiori degli ultimi
    `finestra` giorni, pesi uguali, ribilancio ogni `ribilancio` giorni; con `media` > 0 solo tra quelli sopra la
    loro media a `media` giorni (si compra la debolezza dentro una tendenza buona)."""
    cols = _negoziabili(c)
    px = c[cols]
    r = px / px.shift(finestra) - 1
    if media:
        mm = px.rolling(media, min_periods=media).mean()
        r = r.where(px > mm)
    rango = r.rank(axis=1, ascending=True)
    k = max(1, min(int(primi), len(cols)))
    scelti = (rango <= k).astype(float)
    n = scelti.sum(axis=1)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = scelti.div(n.where(n > 0), axis=0).fillna(0)
    pronto = px.shift(finestra).notna().all(axis=1) & (px.rolling(media).mean().notna().all(axis=1) if media else True)
    return _ogni(pesi.where(pronto, np.nan), ribilancio)


def prefestivi(c: pd.DataFrame, sedute: int = 1) -> pd.DataFrame:
    """Effetto pre-festivo (Ariel 1990; Lakonishok e Smidt 1988): lunghi i negoziabili, pesi uguali, nelle `sedute`
    sedute prima di una chiusura di borsa in un giorno feriale (festivo). Il calendario dei festivi si conosce in
    anticipo, quindi leggere le date successive dell'indice non è look-ahead."""
    cols = _negoziabili(c)
    idx = pd.DatetimeIndex(c.index)
    feriali_dopo = np.array([len(pd.bdate_range(a, b)) - 2 for a, b in zip(idx[:-1], idx[1:])] + [0])
    prima_di_festivo = pd.Series(feriali_dopo > 0, index=idx)  # dopo questa seduta manca almeno un giorno feriale
    tenere = pd.Series(False, index=idx)
    for k in range(int(sedute)):
        tenere |= prima_di_festivo.shift(-k, fill_value=False)
    segnale = tenere.shift(-1, fill_value=False)  # il segnale alla chiusura di t vale per la seduta t+1
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(segnale.to_numpy(float), np.ones(len(cols))) / len(cols)
    return pesi


def giorni_evento(c: pd.DataFrame, segnale: str = "riunioni:FOMC", prima: int = 1, dopo: int = 0) -> pd.DataFrame:
    """Strategie attorno agli eventi programmati (deriva prima del FOMC, Lucca e Moench 2015): lunghi i negoziabili, a
    pesi uguali, per le `prima` sedute che finiscono col giorno dell'evento (1 = solo il giorno dell'annuncio, dalla
    chiusura del giorno prima) e le `dopo` sedute successive. `segnale` vale 1 nei giorni dell'evento, noti in
    anticipo."""
    if segnale not in c.columns:
        raise ValueError(f"giorni_evento: `{segnale}` deve essere nell'universo")
    cols = _negoziabili(c)
    evento = (c[segnale] > 0.5).to_numpy()
    n = len(evento)
    tenere = np.zeros(n, dtype=bool)
    for i in np.flatnonzero(evento):
        tenere[max(0, i - int(prima) + 1):min(n, i + int(dopo) + 1)] = True
    segnale_t = pd.Series(tenere, index=c.index).shift(-1, fill_value=False)  # la decisione a t vale per la seduta t+1
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(segnale_t.to_numpy(float), np.ones(len(cols))) / len(cols)
    return pesi


def picco_vix(c: pd.DataFrame, media: int = 20, soglia: float = 1.3, sedute: int = 5) -> pd.DataFrame:
    """Acquisto dopo il panico (Whaley 2000; Connors, «VIX reversals»): universo [negoziabili, ^VIX]. Quando il VIX
    chiude sopra `soglia` volte la sua media degli ultimi `media` giorni (picco di paura), si comprano i negoziabili
    a pesi uguali per `sedute` sedute; un picco nuovo durante la tenuta la riallunga. Il segnale usa solo la
    chiusura di oggi: il peso vale da domani, come in tutte le regole."""
    cols = _negoziabili(c)
    if "^VIX" not in c.columns or not cols:
        raise ValueError("picco_vix: universo [negoziabili, ^VIX]")
    vix = c["^VIX"]
    rapporto = vix / vix.rolling(media, min_periods=media).mean()
    resto, fuori = 0, []
    for x in rapporto.to_numpy():
        if not math.isfinite(x):
            fuori.append(np.nan)
            continue
        if x > soglia:
            resto = int(sedute)
        fuori.append(1.0 if resto > 0 else 0.0)
        resto = max(0, resto - 1)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = np.outer(np.nan_to_num(fuori), np.ones(len(cols))) / len(cols)
    return pesi.where(rapporto.notna(), np.nan)


def rapporto_regime(c: pd.DataFrame, media: int = 100, ciclici: str = "") -> pd.DataFrame:
    """Regime da un rapporto di prezzi (es. rame/oro: crescita attesa contro paura): i due segnali con `:` nell'ordine
    dell'universo sono numeratore e denominatore (es. yahoo:HG=F, yahoo:GC=F). Se il rapporto è sopra la sua media a
    `media` giorni si tengono a pesi uguali i negoziabili elencati in `ciclici` (separati da virgola), altrimenti
    tutti gli altri negoziabili (difensivi). Solo chiusure di oggi: il peso vale da domani."""
    segnali = [x for x in c.columns if ":" in str(x)]
    cols = _negoziabili(c)
    ciclo = [x.strip() for x in str(ciclici).split(",") if x.strip()]
    difesa = [x for x in cols if x not in ciclo]
    if len(segnali) != 2 or not ciclo or not difesa or any(x not in cols for x in ciclo):
        raise ValueError("rapporto_regime: universo [negoziabili, due segnali con :] e `ciclici` tra i negoziabili")
    rapporto = c[segnali[0]] / c[segnali[1]]
    mm = rapporto.rolling(media, min_periods=media).mean()
    sopra = (rapporto > mm).astype(float)
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    for x in ciclo:
        pesi[x] = sopra / len(ciclo)
    for x in difesa:
        pesi[x] = (1 - sopra) / len(difesa)
    return pesi.where(mm.notna(), np.nan)


def momento_curva(c: pd.DataFrame, finestra: int = 252, salto: int = 21, primi: int = 1, rifugio: str = "SHY",
                  lungo: str = "^TNX", breve: str = "^IRX", ribilancio: int = 21) -> pd.DataFrame:
    """Obbligazioni per scadenza (B-175): a ogni ribilancio le `primi` scadenze col momento migliore, rifugio compreso,
    ma solo se la curva è inclinata in su (rendimento `lungo` sopra `breve`: allungare la scadenza è pagato, il carry di
    Koijen, Moskowitz, Pedersen e Vrugt 2018); a curva piatta o invertita tutto nel `rifugio`, la scadenza più corta."""
    if any(x not in c.columns for x in (rifugio, lungo, breve)) or rifugio not in _negoziabili(c):
        raise ValueError("momento_curva: rifugio negoziabile e i due rendimenti devono essere nell'universo")
    momento = momento_relativo(c, finestra, salto, primi, ribilancio=1)
    pendenza = c[lungo] - c[breve]
    corto = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    corto[rifugio] = 1.0
    pesi = momento.clip(lower=0).where(pendenza > 0, corto)
    return _ogni(pesi.where(momento.notna().all(axis=1) & pendenza.notna(), np.nan), ribilancio)


def pendenza_curva(c: pd.DataFrame, lungo: str = "^TNX", breve: str = "^IRX", soglia: float = 0.0,
                   rifugio: str = "SHY", ribilancio: int = 21) -> pd.DataFrame:
    """Carry dei titoli di Stato (Koijen, Moskowitz, Pedersen e Vrugt 2018; Fama e Bliss 1987): quando la curva è
    inclinata in su (rendimento `lungo` meno `breve` sopra `soglia` punti) si tengono a pesi uguali i negoziabili
    diversi dal `rifugio`, perché allungare la scadenza è pagato; altrimenti tutto nel `rifugio`. Nessun momento."""
    cols = _negoziabili(c)
    if any(x not in c.columns for x in (lungo, breve)) or rifugio not in cols or len(cols) < 2:
        raise ValueError("pendenza_curva: universo [negoziabili con il rifugio, rendimento lungo, rendimento breve]")
    altri = [x for x in cols if x != rifugio]
    pendenza = c[lungo] - c[breve]
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    sopra = pendenza > float(soglia)
    for x in altri:
        pesi[x] = sopra.astype(float) / len(altri)
    pesi[rifugio] = (~sopra).astype(float)
    return _ogni(pesi.where(pendenza.notna(), np.nan), ribilancio)


def pressione_copertura(c: pd.DataFrame, quanti: int = 3, finestra: int = 756, corti: int = 0) -> pd.DataFrame:
    """Pressione di copertura sulle materie prime (de Roon, Nijman e Veld 2000; Basu e Miffre 2013): i negoziabili
    (ETF su future) e le serie `cot:<CODICE>` vanno nello stesso ordine nell'universo. Ogni giorno la pressione di
    ciascun mercato si misura contro la sua storia di `finestra` sedute (z); lunghi a pesi uguali i `quanti` mercati
    dove i produttori sono più corti del solito. Con `corti` 1 si vendono anche i `quanti` dove sono più lunghi (metà
    del capitale per lato). La serie cot: entra già con il ritardo di pubblicazione (vale dal lunedì dopo)."""
    cols = _negoziabili(c)
    segnali = [x for x in c.columns if str(x).startswith("cot:")]
    quanti = int(quanti)
    if not cols or len(cols) != len(segnali):
        raise ValueError("pressione_copertura: universo [negoziabili, poi una serie cot: per ciascuno, stesso ordine]")
    if quanti < 1 or quanti * (2 if int(corti) else 1) > len(cols):
        raise ValueError("pressione_copertura: `quanti` troppo grande per i mercati dell'universo")
    x = c[segnali]
    z = (x - x.rolling(finestra, min_periods=finestra // 2).mean()) / x.rolling(finestra, min_periods=finestra // 2).std()
    z.columns = cols
    rango = z.rank(axis=1, ascending=False, method="first")
    lato = 0.5 if int(corti) else 1.0
    pesi = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    pesi[cols] = (rango <= quanti).astype(float) * lato / quanti
    if int(corti):
        pesi[cols] -= (rango > len(cols) - quanti).astype(float) * lato / quanti
    return pesi.where(z.notna().all(axis=1), np.nan, axis=0)


def quota_short_settori(c: pd.DataFrame, esclusi: int = 3, media: int = 5, finestra: int = 252,
                        ribilancio: int = 5) -> pd.DataFrame:
    """B-171. Volume short FINRA sui settori (Diether, Lee e Werner 2009): negoziabili e serie `finra:<SIMBOLO>`
    nello stesso ordine. La quota short lisciata su `media` sedute si misura contro la sua storia di `finestra`
    sedute (z); si tolgono gli `esclusi` settori con la z più alta e gli altri si tengono a pesi uguali. La serie
    finra: entra già dalla seduta dopo la pubblicazione."""
    cols = _negoziabili(c)
    segnali = [x for x in c.columns if str(x).startswith("finra:")]
    if not cols or len(cols) != len(segnali):
        raise ValueError("quota_short_settori: universo [negoziabili, poi una serie finra: per ciascuno, stesso ordine]")
    if not 0 < int(esclusi) < len(cols):
        raise ValueError("quota_short_settori: `esclusi` tra 1 e il numero dei settori meno uno")
    x = c[segnali].rolling(media, min_periods=media).mean()
    z = (x - x.rolling(finestra, min_periods=finestra // 2).mean()) / x.rolling(finestra, min_periods=finestra // 2).std()
    z.columns = cols
    rango = z.rank(axis=1, ascending=False, method="first")
    tenuti = (rango > int(esclusi)).astype(float) / (len(cols) - int(esclusi))
    pesi = tenuti.where(z.notna().all(axis=1), np.nan)
    return _ogni(pesi.reindex(columns=c.columns, fill_value=0.0), ribilancio)


def momento_ampiezza(c: pd.DataFrame, finestra: int = 252, salto: int = 21, primi: int = 3, ribilancio: int = 21,
                     soglia: float = 50.0) -> pd.DataFrame:
    """B-178. `momento_relativo` con il filtro dell'ampiezza: a ogni ribilancio si tengono i `primi` solo se la serie
    `ampiezza:<PANIERE>` (quota % dei titoli sopra la media a 200 sedute) è sopra `soglia`, altrimenti liquidità fino
    al ribilancio dopo. Stesse date e stessi titoli della rotazione senza filtro."""
    segnali = [x for x in c.columns if str(x).startswith("ampiezza:")]
    if len(segnali) != 1 or not _negoziabili(c):
        raise ValueError("momento_ampiezza: universo [negoziabili, una serie ampiezza:]")
    pesi = momento_relativo(c, finestra=finestra, salto=salto, primi=primi, ribilancio=1)
    aperto = (c[segnali[0]] > float(soglia)).astype(float)
    return _ogni(pesi.mul(aperto, axis=0), ribilancio)


def stagionalita(c: pd.DataFrame, primi: int = 1, anni_min: int = 5, anni_max: int = 0) -> pd.DataFrame:
    """Stagionalità dei rendimenti tra asset (Heston e Sadka 2008; Keloharju, Linnainmaa e Nyberg 2016): per il mese
    che sta per iniziare, media dei rendimenti di ogni simbolo nello stesso mese di calendario degli anni precedenti
    (almeno `anni_min`, al più `anni_max` se > 0); si comprano i `primi` con la media più alta, a pesi uguali, dalla
    chiusura dell'ultimo giorno del mese alla chiusura dell'ultimo giorno del mese dopo."""
    cols = _negoziabili(c)
    idx = c.index
    periodo = idx.to_period("M")
    fine = c[cols].groupby(periodo).last()
    rm = fine.pct_change(fill_method=None)
    punteggio = pd.DataFrame(np.nan, index=rm.index, columns=cols)
    for m in range(1, 13):
        stesso = rm[rm.index.month == m].shift(1)  # solo gli anni prima
        media = (stesso.rolling(int(anni_max), min_periods=int(anni_min)).mean() if anni_max
                 else stesso.expanding(min_periods=int(anni_min)).mean())
        punteggio.loc[media.index] = media
    rango = punteggio.rank(axis=1, ascending=False, method="first")
    k = max(1, min(int(primi), len(cols)))
    mensili = ((rango <= k).astype(float) / k).where(punteggio.notna().all(axis=1), np.nan)
    # il peso del giorno t vale per la seduta t+1: conta il mese di domani
    domani = pd.Series(periodo, index=idx).shift(-1)
    domani.iloc[-1] = periodo[-1]
    pesi = mensili.reindex(pd.PeriodIndex(domani.to_numpy(), freq="M"))
    pesi.index = idx
    return pesi.reindex(columns=c.columns, fill_value=0.0)


REGOLE_MULTI = {"momento_ampiezza": momento_ampiezza, "momento_curva": momento_curva, "pendenza_curva": pendenza_curva, "stagionalita": stagionalita, "quota_short_settori": quota_short_settori, "pressione_copertura": pressione_copertura, "rapporto_regime": rapporto_regime, "picco_vix": picco_vix, "giorni_evento": giorni_evento, "prefestivi": prefestivi, "scambio_livello": scambio_livello, "ritorno_breve": ritorno_breve, "segnale_soglia": segnale_soglia, "insider_grappolo": insider_grappolo, "calendario": calendario, "premio_volatilita": premio_volatilita, "regime_macro": regime_macro,
                "momento_relativo": momento_relativo, "momento_doppio": momento_doppio, "tendenza": tendenza,
                "coppia": coppia, "svolta_mese": svolta_mese, "struttura_vix": struttura_vix,
                "paniere_rsi": paniere_rsi, "carry": carry, "deriva_utili": deriva_utili,
                "pesi_uguali": pesi_uguali, "overnight": overnight, "bassa_volatilita": bassa_volatilita,
                "vicino_massimi": vicino_massimi, "settimana_scadenza": settimana_scadenza}


# ---------------------------------------------------------------- strategia

@dataclass
class StrategiaMulti:
    universo: list
    regola: str
    parametri: dict = field(default_factory=dict)
    prove: dict = field(default_factory=dict)
    direzione: str = "long"
    costi_bps: float = 10.0
    vol_obiettivo: float | None = None
    leva_max: float = 1.0
    dal: date | None = None
    negoziabili: list | None = None  # indici con ^ trattati come investibili (proxy di ricerca, dichiarato)
    tassi: dict | None = None  # simbolo → [tasso lato lungo, tasso lato corto] in % annuo: carry nei rendimenti
    barre: str = "giorno"
    stop_pct: float | None = None
    sedute_max: int | None = None
    liquidita: str | None = None
    serie_liquidita: pd.Series | None = field(default=None, repr=False, compare=False)
    aperture: pd.DataFrame | None = field(default=None, init=False, repr=False, compare=False)

    CAMPI = ("universo", "regola", "parametri", "prove", "direzione", "costi_bps", "vol_obiettivo", "leva_max", "dal",
             "negoziabili", "tassi", "barre", "stop_pct", "sedute_max", "liquidita")

    @classmethod
    def da_blocco(cls, dati: dict) -> "StrategiaMulti":
        extra = set(dati) - set(cls.CAMPI)
        if extra:
            raise ValueError(f"Campi non ammessi nel blocco backtest: {', '.join(sorted(extra))}")
        if not dati.get("regola"):
            raise ValueError("Serve la regola")
        return cls(**dati)

    def __post_init__(self):
        liquidita.valida(self.liquidita)
        if not isinstance(self.universo, list) or not self.universo:
            raise ValueError("universo: una lista di simboli")
        self.universo = [str(x) for x in self.universo]
        if self.negoziabili and not set(self.negoziabili) <= set(self.universo):
            raise ValueError("negoziabili: solo simboli dell'universo")
        for k, v in (self.tassi or {}).items():
            if k not in self.universo or not isinstance(v, list) or len(v) != 2 or not set(v) <= set(self.universo):
                raise ValueError("tassi: simbolo dell'universo → [tasso lungo, tasso corto], entrambi nell'universo")
        if self.regola not in REGOLE_MULTI:
            raise ValueError(f"Regola sconosciuta: {self.regola}. Disponibili: {', '.join(REGOLE_MULTI)}")
        if self.direzione not in ("long", "long_short"):
            raise ValueError("direzione: long oppure long_short")
        if not (0 <= float(self.costi_bps) < 1000):
            raise ValueError("costi_bps non valido")
        if self.vol_obiettivo is not None and not (0 < float(self.vol_obiettivo) < 2):
            raise ValueError("vol_obiettivo: volatilità annua tra 0 e 2 (es. 0.10)")
        if not (0 < float(self.leva_max) <= 3):
            raise ValueError("leva_max tra 0 e 3")
        if self.barre not in ("giorno", "ora"):
            raise ValueError("barre: giorno oppure ora")
        if self.stop_pct is not None and (isinstance(self.stop_pct, bool) or not 0 < float(self.stop_pct) < 100):
            raise ValueError("stop_pct: tra 0 e 100")
        if self.sedute_max is not None and (type(self.sedute_max) is not int or self.sedute_max < 1):
            raise ValueError("sedute_max: numero intero di barre, almeno 1")
        if self.barre == "ora":
            if self.tassi or any(":" in x for x in self.universo):
                raise ValueError("Le barre orarie richiedono prezzi sincroni, senza tassi o fonti giornaliere")
            if self.regola in {"svolta_mese", "prefestivi", "giorni_evento", "premio_volatilita"}:
                raise ValueError(f"{self.regola} richiede barre giornaliere")
        if self.regola == "overnight" and self.barre != "ora":
            raise ValueError("overnight richiede barre orarie USA")

    @property
    def ticker(self) -> str:
        return "+".join(self.universo)

    def combinazioni(self) -> list[dict]:
        if not self.prove:
            return [dict(self.parametri)]
        chiavi = list(self.prove)
        return [{**self.parametri, **dict(zip(chiavi, v))} for v in itertools.product(*self.prove.values())]


# ---------------------------------------------------------------- motore

def allinea(storici: dict[str, pd.Series], dal: date | None = None, barre: str = "giorno") -> pd.DataFrame:
    """Sui feriali, solo istanti comuni per le ore. Il riempimento di 5 buchi vale per i dati giornalieri."""
    if barre == "ora":
        for k, v in storici.items():
            if v.index.has_duplicates:
                raise ValueError(f"{k} ha orari duplicati")
            if len(v) and v.index.equals(v.index.normalize()):
                raise ValueError(f"{k} richiede un indice orario")
    c = pd.concat({k: v.astype(float) for k, v in storici.items()}, axis=1).sort_index()
    copertura = {k: (v.first_valid_index(), v.last_valid_index()) for k, v in c.items()}
    # i segnali FRED ritardati hanno date future: si taglia all'ultimo giorno con un prezzo vero per tutti i simboli
    prezzi = [v.dropna() for k, v in storici.items() if ":" not in str(k)] or [v.dropna() for v in storici.values()]
    ultimo = min((v.index.max() for v in prezzi if len(v)), default=pd.NaT)
    c = c[(c.index.day_of_week < 5) & (c.index <= ultimo)]
    # B-176: una data portata solo da un segnale (es. FINRA o FRED spostati su una festa) non è una seduta: il
    # segnale passa alla seduta dopo col riempimento, ma la riga si toglie. Senza questo la festa prendeva il prezzo
    # del giorno prima e il motore eseguiva alla chiusura dello stesso giorno del dato.
    negoziabili = [k for k in c.columns if ":" not in str(k)]
    seduta = c[negoziabili].notna().any(axis=1) if negoziabili else pd.Series(True, index=c.index)
    if barre == "giorno":
        c = c.ffill(limit=5)
    c = c[seduta].dropna()
    c.attrs["copertura"] = {k: [str(a.date()) if a is not None else None, str(b.date()) if b is not None else None]
                            for k, (a, b) in copertura.items()}
    if dal:
        c = c[c.index >= pd.Timestamp(dal)]
    return c


def _obiettivi(c: pd.DataFrame, s: StrategiaMulti, parametri: dict) -> pd.DataFrame:
    """Pesi grezzi validi dalla barra successiva alla decisione."""
    pesi = REGOLE_MULTI[s.regola](c, **parametri).reindex(columns=c.columns).astype(float)
    segnali = [x for x in c.columns if x not in _negoziabili(c)]
    if segnali:
        pesi[segnali] = 0.0
    if s.direzione == "long":
        pesi = pesi.clip(lower=0)
    return pesi.shift(1)


def _rendimenti_prezzi(c: pd.DataFrame) -> pd.DataFrame:
    ret = c.pct_change()
    for x, (a, b) in (c.attrs.get("tassi") or {}).items():  # il differenziale di tasso si incassa giorno per giorno
        ret[x] = ret[x] + (c[a] - c[b]).shift(1) / 100 / GIORNI
    return ret


def _per_seduta(r: pd.Series, s: StrategiaMulti, tasso: pd.Series | None = None) -> pd.Series:
    """Con il tasso restituisce gli eccessi per lo Sharpe, altrimenti i rendimenti totali."""
    if tasso is not None:
        return bt.per_sharpe(r, tasso)
    return bt.giornaliero(r) if s.barre == "ora" else r


@dataclass(frozen=True)
class SimulazioneMulti:
    """Serie per barra della stessa simulazione, con i costi separati per la prova di robustezza."""

    netti: pd.Series
    esposizione: pd.Series
    pesi: pd.DataFrame
    lordi: pd.Series
    rotazione: pd.Series


def _simula(c: pd.DataFrame, s: StrategiaMulti, pos: pd.DataFrame, dal: pd.Timestamp | None = None) -> SimulazioneMulti:
    """Applica rischio, uscite e costi a una sequenza continua di pesi, anche fra blocchi."""
    negoziabili = _negoziabili(c)
    if s.barre == "ora":
        prezzi = c[negoziabili].to_numpy(dtype=float)
        if not np.isfinite(prezzi).all() or (prezzi <= 0).any():
            raise ValueError("Servono prezzi orari finiti e positivi")
    ret = _rendimenti_prezzi(c)
    if s.regola == "overnight":
        if s.aperture is None:
            raise ValueError("overnight richiede i prezzi di apertura")
        # L'uscita è all'Open, prima del rendimento della prima ora.
        attive = pos.abs().sum(axis=1) > 0
        aperture = s.aperture.reindex(index=c.index, columns=negoziabili)
        eseguite = aperture.loc[attive].to_numpy(dtype=float)
        if ((attive & (c.index.time != time(9, 30))).any()
                or not np.isfinite(eseguite).all() or (eseguite <= 0).any()):
            raise ValueError("overnight richiede l'apertura delle 09:30 dopo ogni ingresso")
        ret[negoziabili] = aperture / c[negoziabili].shift(1) - 1
        ret.loc[~attive, negoziabili] = 0.0
    valide = pos.notna().all(axis=1) & ret[negoziabili].notna().all(axis=1)
    if s.vol_obiettivo:
        grezzi = (pos * ret).sum(axis=1).where(valide)
        if s.barre == "ora":
            # Una sola scala per seduta, stimata sulle sedute precedenti già concluse.
            grezzi = (1 + grezzi).groupby(c.index.normalize()).prod(min_count=1) - 1
        vol = grezzi.rolling(60, min_periods=40).std() * math.sqrt(GIORNI)
        scala = (float(s.vol_obiettivo) / vol).clip(upper=float(s.leva_max)).shift(1)
        if s.barre == "ora":
            scala = pd.Series(scala.reindex(c.index.normalize()).to_numpy(), index=c.index)
        pos = pos.mul(scala, axis=0)
        valide &= scala.notna()
    # Il tetto riguarda il lordo finale, anche se la regola produce due gambe da ±1.
    lordo = pos.abs().sum(axis=1)
    pos = pos.div(lordo.clip(lower=float(s.leva_max)), axis=0) * float(s.leva_max)
    if s.stop_pct is not None or s.sedute_max is not None:
        # I pesi sono già ritardati. La chiusura precedente è l'ultimo prezzo noto.
        # Tolleranza di un epsilon sul rapporto, es. 100 → 90 perde esattamente il 10%.
        stop = None if s.stop_pct is None else float(s.stop_pct) - 100 * np.finfo(float).eps
        for x in negoziabili:
            pos[x] = bt.applica_uscite(pos[x], c[x].shift(1), stop, s.sedute_max)
    lordo = pos.abs().sum(axis=1)
    lordi = (pos * ret).sum(axis=1)
    if s.liquidita:
        # Contano i pesi dopo stop e leva. Né i corti né la leva generano cassa disponibile.
        lordi += (1 - lordo).clip(lower=0) * liquidita.tassi(s, c.index)
    cambi = _rotazione(pos, ret, lordi, s)
    netti = lordi - cambi * float(s.costi_bps) / 10_000
    if dal is not None:  # taglio dopo la rotazione per conservare i pesi di fine allenamento
        valide &= c.index >= dal
    return SimulazioneMulti(netti[valide], lordo[valide], pos[valide], lordi[valide], cambi[valide])


def _rotazione(pos: pd.DataFrame, ret: pd.DataFrame, lordi: pd.Series, s: StrategiaMulti) -> pd.Series:
    """Unità comprate più unità vendute, senza includere la gamba in liquidità.

    Come in Return.portfolio di PerformanceAnalytics, ogni gamba a fine barra vale
    peso iniziale × (1 + rendimento) diviso per la crescita del patrimonio lordo.
    I costi riducono il rendimento, senza retroagire sui pesi della prova di pareggio.
    """
    if s.regola == "overnight":
        return 2 * pos.abs().sum(axis=1)  # apertura e chiusura nello stesso intervallo
    if (lordi <= -1).any():
        raise ValueError("Patrimonio azzerato, pesi effettivi non definiti")
    fine = (pos * (1 + ret)).div(1 + lordi, axis=0)
    scarto = (pos.fillna(0) - fine.shift(1).fillna(0)).abs()
    # Anche un terzo invariato può differire per l'arrotondamento in virgola mobile.
    return scarto.where(scarto > 10 * np.finfo(float).eps, 0).sum(axis=1)


def rendimenti_multi(c: pd.DataFrame, s: StrategiaMulti, parametri: dict) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """Rendimenti netti, esposizione lorda e pesi tenuti per barra."""
    c = _marca(c, s)
    sim = _simula(c, s, _obiettivi(c, s, parametri))
    return sim.netti, sim.esposizione, sim.pesi


def _trade_multi(pos: pd.DataFrame) -> int:
    """Aperture o inversioni di una posizione su un simbolo."""
    p = np.sign(pos.fillna(0).round(6))
    return int(((p != p.shift(1)) & (p != 0)).sum().sum())


def _riassunto(r: pd.Series, sim: SimulazioneMulti, tasso: pd.Series | None = None) -> dict:
    d = bt.riassunto(r, sim.esposizione, tasso)
    d["trade"] = _trade_multi(sim.pesi)
    d["esposizione_lorda_media"] = float(sim.esposizione.mean())
    d["rotazione_annua"] = float(sim.rotazione.sum() / len(r) * GIORNI)
    return d


def walk_forward_multi(c: pd.DataFrame, s: StrategiaMulti, fold: int = bt.FOLD):
    sim, scelte = walk_forward_multi_dettaglio(c, s, fold)
    return sim.netti, sim.esposizione, sim.pesi, scelte


def walk_forward_multi_dettaglio(c: pd.DataFrame, s: StrategiaMulti,
                                 fold: int = bt.FOLD) -> tuple[SimulazioneMulti, list[dict]]:
    """Restituisce anche lordi e rotazione fuori campione a scelte e uscite fissate."""
    c = _marca(c, s)
    combinazioni = s.combinazioni()
    tasso = liquidita.tassi(s, c.index)
    tagli = np.linspace(0, len(c), fold + 1, dtype=int)
    pezzi, scelte = [], []
    for k in range(1, fold):
        passato = c.iloc[:tagli[k]]
        migliore = max(combinazioni,
                       key=lambda p: np.nan_to_num(bt.sharpe(_per_seduta(rendimenti_multi(passato, s, p)[0], s, tasso)),
                                                    nan=-np.inf))
        # Il primo tratto include il riscaldamento. Poi si raccordano solo i pesi scelti,
        # così un cambio di parametri non cancella i costi o un blocco dopo lo stop.
        pesi = _obiettivi(c.iloc[:tagli[k + 1]], s, migliore)
        pezzi.append(pesi if k == 1 else pesi.iloc[tagli[k]:])
        inizio = c.index[tagli[k]]
        scelte.append({"blocco": k, "dal": str(inizio.date()), "parametri": migliore})
        if s.barre == "ora":
            scelte[-1]["prima_barra"] = inizio.isoformat()
    sim = _simula(c, s, pd.concat(pezzi), dal=c.index[tagli[1]])
    for k, scelta in enumerate(scelte, 1):
        blocco = sim.netti.loc[c.index[tagli[k]]:c.index[tagli[k + 1] - 1]]
        scelta["sharpe_blocco"] = bt.sharpe(_per_seduta(blocco, s, tasso))
    return sim, scelte


def _chi_limita(c: pd.DataFrame) -> str:
    """I simboli che accorciano la storia comune: inizio più tardo e fine più presto."""
    cop = {k: v for k, v in (c.attrs.get("copertura") or {}).items() if v[0] and v[1]}
    if not cop:
        return ""
    tardi = sorted(cop, key=lambda k: cop[k][0], reverse=True)[:3]
    presto = sorted(cop, key=lambda k: cop[k][1])[:3]
    return ("; inizi più tardi: " + ", ".join(f"{k} {cop[k][0]}" for k in tardi)
            + "; fini più presto: " + ", ".join(f"{k} {cop[k][1]}" for k in presto))


def esamina_multi(c: pd.DataFrame, s: StrategiaMulti, *, regimi: bt.StoricoRegimi | None = None) -> dict:
    orarie = s.barre == "ora"
    sedute = c.index.normalize().nunique()
    if not orarie and sedute < len(c):
        raise ValueError("Più prezzi nella stessa seduta, specificare barre: ora")
    if orarie and len(c) > 1 and sedute == len(c):
        raise ValueError("Dati orari assenti, c'è un solo prezzo per seduta")
    if orarie and (c.index.has_duplicates or not c.index.is_monotonic_increasing):
        raise ValueError("Servono orari crescenti senza duplicati")
    anni = sedute / GIORNI
    minimo = bt.ANNI_MINIMI_ORA if orarie else bt.ANNI_MINIMI
    base = {"ticker": s.ticker, "universo": s.universo, "regola": s.regola, "direzione": s.direzione,
            "barre": s.barre, "stop_pct": s.stop_pct, "sedute_max": s.sedute_max,
            "costi_bps": s.costi_bps, "vol_obiettivo": s.vol_obiettivo, "leva_max": s.leva_max,
            "tasso_privo_di_rischio": s.liquidita or "zero (dichiarato)", "anni_di_storia": round(anni, 1),
            "tentativi": len(s.combinazioni()),
            "storia_dal": str(c.index[0].date()) if len(c) else None}
    if anni < minimo:
        return {**base, "verdetto": "DATI INSUFFICIENTI",
                "motivo": f"servono almeno {minimo:g} anni di storia comune, ce ne sono {anni:.1f}".replace(
                    ".", ",") + _chi_limita(c)}
    if s.regola == "overnight" and time(15, 30) not in c.index.time:
        raise ValueError("overnight richiede la barra delle 15:30 di New York")
    tasso = liquidita.tassi(s, c.index)
    tutti = {json.dumps(p, sort_keys=True): _per_seduta(rendimenti_multi(c, s, p)[0], s, tasso)
             for p in s.combinazioni()}
    sharpe_tutti = [bt.sharpe(r) for r in tutti.values()]
    sim, scelte = walk_forward_multi_dettaglio(c, s)
    r_wf = sim.netti
    if r_wf.empty:
        return {**base, "verdetto": "DATI INSUFFICIENTI", "motivo": "nessuna barra valida fuori campione"}
    cm = _marca(c, s)
    neg = _negoziabili(cm)
    # B-006c. Anche se il primo giorno è parziale, il confronto usa esattamente le stesse barre.
    r_eq = _rendimenti_prezzi(cm)[neg].mean(axis=1).reindex(r_wf.index)
    # CEO 22/12: l'indice alla stessa esposizione media è il mix fisso con i pesi medi della strategia
    pesi = sim.pesi.reindex(columns=neg).reindex(r_wf.index).fillna(0).mean()
    lorda = float(pesi.abs().sum())
    r_pm = ((_rendimenti_prezzi(cm)[neg].reindex(r_wf.index).fillna(0) * (pesi / lorda)).sum(axis=1)
            if lorda > 0 else None)
    if orarie:
        tasso = liquidita.giornalieri(tasso, r_wf.index)
    r_wf, r_eq = _per_seduta(r_wf, s), _per_seduta(r_eq, s)
    if r_pm is not None:
        r_pm = _per_seduta(r_pm, s)
    oos = _riassunto(r_wf, sim, tasso)
    dsr = bt.sharpe_deflazionato(liquidita.eccesso(r_wf, tasso), len(sharpe_tutti), sharpe_tutti)
    eq = bt.riassunto(r_eq, pd.Series(1.0, index=r_eq.index), tasso)
    verdetto, motivo = bt.giudica(oos, dsr, eq)
    quota = oos["esposizione_lorda_media"]
    pe = bt.pari_esposizione(r_eq, quota, tasso)
    pm = bt.pari_esposizione(r_pm, lorda, tasso) if r_pm is not None else None
    if pm is not None:
        pm["pesi"] = {k: float(v) for k, v in pesi.items() if abs(v) > 1e-9}
    avviso = bt.avviso_indice(oos, ("pesi uguali a pari esposizione", pe), ("pesi medi fissi della strategia", pm))
    if orarie and verdetto == "PROMOSSA":
        verdetto = "DA RIVEDERE"
        motivo = "supera le soglie, ma lo storico orario gratuito è limitato a 730 giorni"
    from .fonti_quant import AVVISI

    proxy = ((" Avvisi sui dati: " + "; ".join(AVVISI) + ".") if AVVISI and any(":" in x for x in s.universo)
             else "")
    proxy += (f" Indici usati come investibili (proxy di ricerca, non comprabili così): {', '.join(s.negoziabili)}."
             if s.negoziabili else "")
    note = (f"Universo {', '.join(s.universo)} (i simboli con ^ sono solo segnali); storia comune dal "
            f"{base['storia_dal']}. Esposizione lorda media {bt._f(oos['esposizione_lorda_media'])}, rotazione "
            f"annua {bt._f(oos['rotazione_annua'])} volte il capitale"
            + (f", volatilità obiettivo {bt._f(float(s.vol_obiettivo), True)} con leva massima "
               f"{bt._f(float(s.leva_max))}" if s.vol_obiettivo else "") + ". Il confronto è il portafoglio a pesi "
            "uguali dei simboli negoziabili, senza costi." + proxy)
    if orarie:
        note += " Confronto ribilanciato a ogni barra comune. Finestre e ribilanciamenti espressi in barre."
    if s.regola == "overnight":
        note += (" Ingresso alla chiusura della barra USA delle 15:30 e uscita all'apertura delle 09:30 "
                 "successive, ora di New York. Costi su entrambi i lati.")
    else:
        note += " Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato."
    if s.stop_pct is not None:
        note += f" Stop per simbolo alla chiusura con perdita di almeno {float(s.stop_pct):g}% dall'ingresso."
    if s.sedute_max is not None:
        note += f" Durata massima di {s.sedute_max} barre per posizione."
    if s.stop_pct is not None or s.sedute_max is not None:
        note += " Dopo l'uscita la quota resta liquida finché il segnale si azzera o cambia verso."
    return {**base, "verdetto": verdetto, "motivo": motivo, "fuori_campione": oos, "sharpe_deflazionato": dsr,
            "compra_e_tieni_stesso_periodo": eq, "nome_confronto": "Pesi uguali", "note": note,
            "esposizione_media": quota, "compra_e_tieni_pari_esposizione": pe,
            "compra_e_tieni_pesi_medi": pm, "avviso_indice": avviso,
            "scelte_walk_forward": scelte, "sharpe_in_campione_per_combinazione": dict(zip(tutti, sharpe_tutti)),
            "combinazioni": bt.per_combinazione(s.combinazioni(), sharpe_tutti),
            "per_regime": bt.per_regime(r_wf, r_eq, regimi, tasso),
            "curva_fuori_campione": bt.curva_settimanale(r_wf, r_eq)}


def _csv_orario(file: Path, overnight: bool) -> tuple[pd.Series, pd.Series | None]:
    """Come Yahoo, gli orari senza fuso si intendono già in ora di New York."""
    df = pd.read_csv(file)
    df.columns = df.columns.str.lower()
    orario = next((x for x in ("datetime", "date", "data") if x in df), None)
    chiusura = next((x for x in ("close", "chiusura", "adj close") if x in df), None)
    apertura = next((x for x in ("open", "apertura") if x in df), None)
    if not orario or not chiusura:
        raise ValueError(f"{file.name} richiede data e ora, e prezzo di chiusura")
    if overnight and not apertura:
        raise ValueError(f"{file.name} richiede il prezzo di apertura per overnight")
    con_fuso = df[orario].astype(str).str.contains(r"(?:Z|[+-]\d\d:?\d\d)$")
    if con_fuso.any() and not con_fuso.all():
        raise ValueError(f"{file.name} mescola orari con e senza fuso")
    indice = pd.DatetimeIndex(pd.to_datetime(df[orario], utc=bool(con_fuso.any())))
    if indice.tz is not None:
        indice = indice.tz_convert("America/New_York").tz_localize(None)
    df.index = indice
    return df[chiusura].astype(float), df[apertura].astype(float) if overnight else None


def carica(s: StrategiaMulti, csv_dir=None) -> pd.DataFrame:
    """Storici di tutto l'universo da una cartella di CSV (<simbolo>.csv) o da Yahoo."""
    liquidita.carica(s, csv_dir)
    storici = {}
    aperture = {}
    for t in s.universo:
        if csv_dir:
            file = Path(csv_dir) / f"{t.replace(':', '_')}.csv"
            if s.barre == "ora":
                storici[t], apertura = _csv_orario(file, s.regola == "overnight")
                if apertura is not None:
                    aperture[t] = apertura
            else:
                storici[t] = bt.storico_csv(file)
        elif ":" in t:  # pragma: no cover - rete: fred:<ID>, sue:<TICKER>
            from .fonti_quant import storico_segnale

            storici[t] = storico_segnale(t)
        else:  # pragma: no cover - rete, gira solo in Actions
            storici[t] = bt.storico_yahoo(t, barre=s.barre)
            if s.regola == "overnight":
                aperture[t] = bt.storico_yahoo(t, "Open", barre=s.barre)
    c = allinea(storici, s.dal, s.barre)
    if aperture:
        s.aperture = pd.DataFrame(aperture).reindex(c.index)
    return c
