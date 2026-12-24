"""Costi reali, capitale minimo, prezzo d'entrata e stress delle promosse (B-187, per la pagina Strategie dell'Hub).

- **Capitale minimo**: con le commissioni IBKR Pro a scaglioni, il capitale oltre il quale la commissione minima per
  ordine non supera il costo per lato già usato nel backtest della strategia (soglia dichiarata). Sotto, i numeri del
  backtest sono ottimisti.
- **Sharpe con i costi reali** a un capitale dato: interpolazione lineare tra lo Sharpe fuori campione ai costi del
  backtest e quello ai costi doppi della robustezza (`dati/backtest/robustezza/<scheda>.json`); oltre i costi doppi è
  un'estrapolazione grezza, segnata come tale.
- **Entrata all'apertura**: dal ricalcolo indipendente `dati/backtest/entrata_apertura.json` (repo pubblico).
- **Stress del portafoglio a rischio pari**: ricostruito dalle curve settimanali fuori campione delle componenti
  (pesi ∝ 1/volatilità a 52 settimane, ribilancio ogni 4 settimane): crisi storiche, correlazioni, costi doppi, una
  componente alla volta fuori.

Il listino è in `config/desk.yaml` (`costi_reali:`), con i valori letti il 21/12/2026 come riserva.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

LISTINO = {
    "fonte": "IBKR Pro, listino pubblico letto il 21/12/2026; Xetra e Milano con le tasse di borsa lette il 22/12/2026",
    "cambio_eurusd": 1.17,
    # minimo per ordine in valuta del mercato: a scaglioni (con compensazione e tasse stimate) e fisso.
    # Europa a scaglioni (interactivebrokers.ie, 22/12): commissione 0,05% min 1,25 € + tasse passate al cliente.
    # Xetra ETF: borsa 0,0072% min 0,90 € (ordini standard; 0,50 € se classificati retail) + compensazione
    # 0,02 € + 0,0008% + 0,01 € di vigilanza ≈ 2,19 € fino a ~2.500 €. Borsa Italiana ETF: borsa 0,60 pb min 1,20 €
    # + compensazione 0,265 € ≈ 2,72 €. Fissa SmartRouting: 0,05% min 3 €, tasse comprese.
    "mercati": {"usa": {"valuta": "USD", "scaglioni": 0.37, "fisso": 1.00},
                "xetra": {"valuta": "EUR", "scaglioni": 2.19, "fisso": 3.00},
                "milano": {"valuta": "EUR", "scaglioni": 2.72, "fisso": 3.00}},
    "capitale_per_strategia": 1000.0,
}
CRISI = [("2008-09-01", "2009-03-09", "Lehman"), ("2011-07-22", "2011-10-03", "Agosto 2011"),
         ("2015-08-01", "2016-02-11", "2015-16"), ("2018-10-01", "2018-12-24", "4° trim. 2018"),
         ("2020-02-19", "2020-03-23", "Covid"), ("2022-01-03", "2022-10-12", "2022"),
         ("2025-02-19", "2025-04-08", "Dazi 2025")]
# una gamba alla volta anche se l'universo ha più simboli
REGOLE_UNA_GAMBA = {"regime_macro", "segnale_soglia", "sopra_media", "rsi_ritorno", "rapporto_regime"}


def listino(config_dati: dict | None) -> dict:
    l = json.loads(json.dumps(LISTINO))
    extra = (config_dati or {}).get("costi_reali") or {}
    for k, v in extra.items():
        if k == "mercati" and isinstance(v, dict):
            for m, x in v.items():
                l["mercati"].setdefault(m, {}).update(x)
        else:
            l[k] = v
    return l


def mercato(simbolo: str) -> str | None:
    s = str(simbolo)
    if s.endswith(".DE"):
        return "xetra"
    if s.endswith(".MI"):
        return "milano"
    if "-USD" in s or s.startswith("^") or ":" in s or "=" in s or "." in s:
        return None  # cripto, indici, segnali, valute, altre borse: commissioni non verificate
    return "usa"


def minimo_eur(l: dict, m: str, piano: str = "scaglioni") -> float:
    x = l["mercati"][m]
    return x[piano] / l["cambio_eurusd"] if x["valuta"] == "USD" else x[piano]


def gambe(strategia) -> tuple[int, str | None]:
    """(gambe tenute insieme, mercato) dalla scheda: `primi` se c'è, una sola per le regole che tengono un titolo
    alla volta, altrimenti i simboli negoziabili. Mercato None se misto o non verificato."""
    if not hasattr(strategia, "universo"):
        return 1, mercato(strategia.ticker)
    negoziabili = [s for s in strategia.universo if mercato(s) is not None]
    mercati = {mercato(s) for s in strategia.universo if not str(s).startswith("^") and ":" not in str(s)}
    m = mercati.pop() if len(mercati) == 1 else None
    p = strategia.parametri or {}
    if p.get("primi"):
        return int(p["primi"]), m
    if strategia.regola in REGOLE_UNA_GAMBA:
        return 1, m
    return max(1, len(negoziabili)), m


def capitale_minimo(n_gambe: int, minimo: float, costo_bps: float) -> float:
    """Capitale con cui ogni gamba (capitale / gambe) paga al massimo `costo_bps` di commissione minima."""
    return n_gambe * minimo / (costo_bps / 10_000)


def costo_effettivo_bps(capitale: float, n_gambe: int, minimo: float) -> float:
    return minimo / (capitale / n_gambe) * 10_000


def sharpe_con_costo(sr: float, sr_doppi: float, costo: float, nuovo: float) -> tuple[float, bool]:
    """Sharpe al costo `nuovo` per interpolazione tra `costo` (sr) e 2·`costo` (sr_doppi); True se estrapolato."""
    s = sr - (nuovo - costo) / costo * (sr - sr_doppi)
    return s, nuovo > 2 * costo


def per_strategia(nome: str, strategia, rob: dict | None, entrata: dict | None, l: dict) -> dict:
    n, m = gambe(strategia)
    out = {"id": nome, "gambe": n, "mercato": m, "costo_backtest_bps": float(strategia.costi_bps)}
    if m is None:
        out["nota"] = "commissioni non verificate per questo mercato"
    else:
        mn_s, mn_f = minimo_eur(l, m, "scaglioni"), minimo_eur(l, m, "fisso")
        out["capitale_minimo"] = round(capitale_minimo(n, mn_s, strategia.costi_bps), -1)
        cap = float(l["capitale_per_strategia"])
        out["costo_reale_bps"] = {"scaglioni": round(costo_effettivo_bps(cap, n, mn_s), 1),
                                  "fisso": round(costo_effettivo_bps(cap, n, mn_f), 1)}
        if rob and rob.get("sharpe_fuori_campione") is not None and rob.get("sharpe_costi_doppi") is not None:
            for piano, c in out["costo_reale_bps"].items():
                s, extra = sharpe_con_costo(rob["sharpe_fuori_campione"], rob["sharpe_costi_doppi"],
                                            float(rob.get("costi_bps") or strategia.costi_bps), c)
                out.setdefault("sharpe_reale", {})[piano] = {"sharpe": round(s, 2), "stima_grezza": extra}
    if rob:
        out["sharpe_backtest"] = rob.get("sharpe_fuori_campione")
        out["sharpe_costi_doppi"] = rob.get("sharpe_costi_doppi")
        p = rob.get("costo_di_pareggio")
        out["pareggio_bps"] = p.get("bps") if isinstance(p, dict) else p
    if entrata:
        out["entrata"] = {"chiusura": entrata["chiusura"]["sharpe"], "apertura": entrata["apertura"]["sharpe"],
                          "scarto": entrata["scarto_sharpe"], "dal": entrata.get("dal")}
    return out


# --- stress del portafoglio a rischio pari --------------------------------------------------------------------

def _settimanali(cartella: Path, nome: str) -> pd.Series | None:
    p = cartella / f"{nome}.json"
    if not p.is_file():
        return None
    c = (json.loads(p.read_text(encoding="utf-8")).get("curva_fuori_campione") or {})
    if not c.get("date"):
        return None
    return pd.Series(c["strategia"], index=pd.to_datetime(c["date"])).pct_change()


def _tetto_riga(w: pd.Series, tetto: float) -> pd.Series:
    """Nessun peso sopra `tetto`; l'eccesso va agli altri in proporzione, ripetendo (somma resta 1)."""
    w = w.copy()
    for _ in range(len(w)):
        sopra = w > tetto + 1e-12
        if not sopra.any() or tetto * len(w) < 1:
            break
        eccesso = (w[sopra] - tetto).sum()
        w[sopra] = tetto
        liberi = ~sopra & (w < tetto)
        if not liberi.any() or w[liberi].sum() == 0:
            break
        w[liberi] += eccesso * w[liberi] / w[liberi].sum()
    return w


def applica_tetti(w: pd.DataFrame, tetto_strategia: float | None = None, famiglie: dict[str, str] | None = None,
                  tetto_famiglia: float | None = None) -> pd.DataFrame:
    """Tetti di peso in capitale: per strategia e/o per famiglia (quote proporzionali dentro la famiglia).
    Con entrambi si applicano a turno finché i pesi non cambiano più."""
    def una(riga: pd.Series) -> pd.Series:
        if riga.isna().any():
            return riga
        x = riga.copy()
        for _ in range(20):
            prima = x.copy()
            if tetto_strategia:
                x = _tetto_riga(x, tetto_strategia)
            if famiglie and tetto_famiglia:
                fam = pd.Series({k: famiglie.get(k, k) for k in x.index})
                tot = x.groupby(fam).sum()
                nuovo = _tetto_riga(tot, tetto_famiglia)
                quota = (nuovo / tot.replace(0, np.nan)).fillna(0)
                x = x * fam.map(quota)
            if (x - prima).abs().max() < 1e-9:
                break
        return x
    return w.apply(una, axis=1)


def rischio_pari_settimanale(r: pd.DataFrame, finestra: int = 52, ogni: int = 4,
                             tetti: dict | None = None) -> tuple[pd.Series, pd.DataFrame]:
    vol = r.rolling(finestra, min_periods=finestra // 2).std()
    w = (1 / vol).div((1 / vol).sum(axis=1), axis=0)
    if tetti:
        w = applica_tetti(w, **tetti)
    w = w.iloc[::ogni].reindex(r.index).ffill().shift(1)
    return (w * r).sum(axis=1, min_count=1).dropna(), w


def misure(x: pd.Series) -> dict:
    x = x.dropna()
    v = (1 + x).cumprod()
    return {"sharpe": round(float(x.mean() / x.std() * math.sqrt(52)), 2),
            "rendimento_annuo": round(float(v.iloc[-1] ** (52 / len(x)) - 1), 4),
            "volatilita": round(float(x.std() * math.sqrt(52)), 4),
            "max_drawdown": round(float((v / v.cummax() - 1).min()), 4), "dal": str(x.index[0].date())}


def stress(r: pd.DataFrame, mercato_rif: pd.Series | None, aggravio: dict[str, float] | None = None) -> dict:
    p, w = rischio_pari_settimanale(r)
    out = {"componenti": list(r.columns), "portafoglio": misure(p)}
    if mercato_rif is not None:
        out["mercato"] = misure(mercato_rif.reindex(p.index))
    wm = w.reindex(p.index).mean()
    cov = r.cov().to_numpy()
    rc = wm.to_numpy() * (cov @ wm.to_numpy())
    out["pesi_medi"] = {k: round(float(v), 3) for k, v in wm.items()}
    out["quota_rischio"] = {k: round(float(v), 3) for k, v in zip(r.columns, rc / rc.sum())}
    if aggravio:
        out["costi_doppi"] = misure(rischio_pari_settimanale(r - pd.Series(aggravio).reindex(r.columns).fillna(0))[0])
    if len(r.columns) > 2:
        out["senza"] = {k: misure(rischio_pari_settimanale(r.drop(columns=k))[0]) for k in r.columns}
    c = r.corr().to_numpy()
    iu = np.triu_indices(len(r.columns), 1)
    out["correlazione_media"] = round(float(c[iu].mean()), 2)
    if mercato_rif is not None:
        m = mercato_rif.reindex(r.index)
        peggiori = m < m.quantile(0.1)
        out["correlazione_settimane_peggiori"] = round(float(r[peggiori].corr().to_numpy()[iu].mean()), 2)
    vol = (r.std() * math.sqrt(52)).to_numpy()
    s = np.outer(vol, vol)
    scen = {}
    for rho in (0.5, 0.8, 1.0):
        C = np.full((len(vol), len(vol)), rho)
        np.fill_diagonal(C, 1.0)
        scen[str(rho)] = round(float(np.sqrt(wm.to_numpy() @ (C * s) @ wm.to_numpy())), 4)
    out["volatilita_con_correlazione"] = scen
    crisi = []
    for a, b, nome in CRISI:
        x = p[(p.index >= a) & (p.index <= b)]
        if len(x) > 2:
            riga = {"crisi": nome, "portafoglio": round(float((1 + x).prod() - 1), 4)}
            if mercato_rif is not None:
                riga["mercato"] = round(float((1 + mercato_rif.reindex(x.index).fillna(0)).prod() - 1), 4)
            crisi.append(riga)
    out["crisi"] = crisi
    return out


def stress_promosse(cartella_backtest: Path, componenti: list[str], rob: dict[str, dict]) -> dict | None:
    serie = {k: _settimanali(cartella_backtest, k) for k in componenti}
    serie = {k: v for k, v in serie.items() if v is not None}
    if len(serie) < 2:
        return None
    tutte = pd.DataFrame(serie)
    r = tutte.dropna()
    rif = None
    for k in componenti:  # il confronto «compra e tieni» della prima componente su un indice (SPY)
        p = cartella_backtest / f"{k}.json"
        if p.is_file():
            c = json.loads(p.read_text(encoding="utf-8")).get("curva_fuori_campione") or {}
            if c.get("confronto") and json.loads(p.read_text(encoding="utf-8")).get("ticker") == "SPY":
                rif = pd.Series(c["confronto"], index=pd.to_datetime(c["date"])).pct_change()
                break
    aggravio = {}
    for k in r.columns:
        x, d = rob.get(k) or {}, json.loads((cartella_backtest / f"{k}.json").read_text(encoding="utf-8"))
        be = (x.get("costo_di_pareggio") or {}).get("bps") if isinstance(x.get("costo_di_pareggio"), dict) else None
        cb, ra = x.get("costi_bps"), (d.get("fuori_campione") or {}).get("rendimento_annuo")
        if be and cb and ra and be > cb:
            aggravio[k] = cb * ra / (be - cb) / 52  # rendimento perso a settimana raddoppiando i costi
    out = stress(r, rif, aggravio)
    # le componenti con la storia più corta (es. cripto dal 2019) tagliano via le crisi più vecchie: la stessa prova
    # sulle componenti che partono entro il 2014, per vedere 2015-16, 2018 e Covid
    inizi = tutte.apply(lambda s: s.first_valid_index())
    lunghe = [k for k in tutte.columns if inizi[k] <= pd.Timestamp("2014-12-31")]
    if 2 <= len(lunghe) < len(tutte.columns):
        rl = tutte[lunghe].dropna()
        out["storia_lunga"] = stress(rl, rif, {k: v for k, v in aggravio.items() if k in lunghe})
    return out


def costruisci(radice: Path, config_dati: dict | None = None) -> dict:
    from . import backtest as bt
    from .combinata import StrategiaCombinata

    l = listino(config_dati)
    cart = radice / "dati" / "backtest"
    reg_p = radice / "dati" / "paper" / "registro.json"
    registro = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.is_file() else {}
    ent_p = cart / "entrata_apertura.json"
    entrate = {e["scheda"]: e for e in (json.loads(ent_p.read_text(encoding="utf-8")).get("confronti") or [])} \
        if ent_p.is_file() else {}
    righe, combinate = [], []
    rob_tutte = {}
    for nome, v in sorted(registro.items()):
        if v.get("lega") != "promosse" or v.get("stato") != "attiva":
            continue
        scheda = radice / "idee" / "strategie" / f"{nome}.md"
        if not scheda.is_file():
            continue
        s = bt.leggi_strategia(scheda.read_text(encoding="utf-8"))
        if isinstance(s, StrategiaCombinata):
            combinate.append((nome, s))
            continue
        rp = cart / "robustezza" / f"{nome}.json"
        rob = json.loads(rp.read_text(encoding="utf-8")) if rp.is_file() else None
        rob_tutte[nome] = rob or {}
        righe.append(per_strategia(nome, s, rob, entrate.get(nome), l))
    out = {"listino": l, "soglia": "commissione minima a scaglioni ≤ costo per lato del backtest",
           "strategie": righe, "rischio_pari": None}
    for nome, s in combinate[:1]:
        comp = [Path(c).stem for c in s.componenti]
        for c in comp:
            if c not in rob_tutte:
                rp = cart / "robustezza" / f"{c}.json"
                rob_tutte[c] = json.loads(rp.read_text(encoding="utf-8")) if rp.is_file() else {}
        st = stress_promosse(cart, comp, rob_tutte)
        if st:
            # capitale minimo del portafoglio: ogni gamba di ogni componente, al suo peso medio
            vincoli = {}
            for c in comp:
                f = radice / "idee" / "strategie" / f"{c}.md"
                if not f.is_file() or c not in st["pesi_medi"]:
                    continue
                cs = bt.leggi_strategia(f.read_text(encoding="utf-8"))
                n, m = gambe(cs)
                if m is None:
                    continue
                vincoli[c] = round(capitale_minimo(n, minimo_eur(l, m), cs.costi_bps) / st["pesi_medi"][c], -2)
            st["capitale_minimo_per_componente"] = vincoli
            st["capitale_minimo"] = max(vincoli.values()) if vincoli else None
        out["rischio_pari"] = {"id": nome, **(st or {})}
    out["europa"] = europa(radice, righe)
    return out


def europa(radice: Path, righe: list[dict]) -> dict:
    """Cosa si compra davvero da un conto UE (niente ETF USA senza KID): per ogni promossa l'equivalente UCITS del
    paper, lo Sharpe del backtest eseguito lì il giorno dopo (valuta dello strumento e in euro), i costi della borsa
    europea e il paper della versione UCITS. Legge `dati/backtest/ucits.json` e `ucits_paper.json` (motore pubblico)."""
    from . import ucits

    cart = radice / "dati" / "backtest"
    bt_ = json.loads((cart / "ucits.json").read_text(encoding="utf-8")) if (cart / "ucits.json").is_file() else {}
    pp = json.loads((cart / "ucits_paper.json").read_text(encoding="utf-8")) \
        if (cart / "ucits_paper.json").is_file() else {}
    costi_bt = {r["id"]: r.get("costo_backtest_bps") for r in righe}
    per_scheda: dict[str, list] = {}
    for c in bt_.get("confronti") or []:
        per_scheda.setdefault(c["scheda"], []).append(c)
    out = []
    for nome, conf in per_scheda.items():
        primo = conf[0]
        if "errore" in primo:
            out.append({"id": nome, "errore": primo["errore"]})
            continue
        mappa = primo["mappa"]
        legs = primo.get("gambe") or 1
        cbt = costi_bt.get(nome)
        minimo = None
        if cbt:
            l = ucits.LISTINI[ucits.borsa(next(iter(mappa.values())))]
            m_eur = l["minimo"] / ucits.EURUSD if l["valuta"] == "USD" else l["minimo"]
            minimo = round(legs * m_eur / (cbt / 10_000), -1)
        pap = (pp.get("strategie") or {}).get(nome) or {}
        out.append({
            "id": nome, "strumenti": sorted(set(mappa.values())), "gambe": legs, "costo_bps": primo["costo_ucits_bps"],
            "dal": (primo.get("ucits") or {}).get("dal"),
            "sharpe_usa": (primo.get("usa") or {}).get("sharpe"), "sharpe_ucits": (primo.get("ucits") or {}).get("sharpe"),
            "sharpe_usa_eur": (primo.get("usa_eur") or {}).get("sharpe"),
            "sharpe_ucits_eur": (primo.get("ucits_eur") or {}).get("sharpe"),
            "dd_ucits_eur": (primo.get("ucits_eur") or primo.get("ucits") or {}).get("max_drawdown"),
            "alternative": [{"strumenti": sorted(set(c["mappa"].values())), "sharpe": (c.get("ucits") or {}).get("sharpe"),
                             "sharpe_eur": (c.get("ucits_eur") or {}).get("sharpe")} for c in conf[1:] if "errore" not in c],
            "capitale_costi_backtest": minimo,
            "paper": {k: pap.get(k) for k in ("dal", "rendimento", "max_drawdown", "trade", "posizione_prossima",
                                             "errore")} if pap else None})
    return {"generato": bt_.get("generato"), "paper_generato": pp.get("generato"), "listini": bt_.get("listini"),
            "strategie": out}
