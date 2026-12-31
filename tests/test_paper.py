import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import paper
from desk.config import carica_config

BLOCCO_SPY = """```backtest
ticker: SPY
regola: incrocio_medie
prove: {veloce: [5, 10], lenta: [30]}
direzione: long
costi_bps: 10
```"""
BLOCCO_MULTI = """```backtest
universo: [AAA, BBB]
regola: tendenza
parametri: {finestra: 40, vol_finestra: 20, ribilancio: 1}
direzione: long
costi_bps: 10
```"""


def _strategia(radice, nome, stato, blocco, verdetto="PROMOSSA"):
    f = radice / "idee" / "strategie" / f"{nome}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# {nome}\nFamiglia: strategia · Stato: {stato}\n\n{blocco}\n\n## Backtest (2026-12-01)\n\n"
                 f"**Verdetto: {verdetto}** · ok.\n", encoding="utf-8")
    return f


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2025-01-01", "2026-12-11")
    csv = tmp_path / "csv"
    csv.mkdir()
    for t in ("SPY", "AAA", "BBB"):
        close = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, len(idx))))
        pd.DataFrame({"Date": idx, "Open": close * 0.999, "Close": close}).to_csv(csv / f"{t}.csv", index=False)
    _strategia(tmp_path, "spy", "promossa → paper trading", BLOCCO_SPY)
    _strategia(tmp_path, "multi", "promossa → paper trading", BLOCCO_MULTI)
    _strategia(tmp_path, "solo-motore", "da rivedere (promossa dal motore, non dal quant)", BLOCCO_SPY)
    _strategia(tmp_path, "bocciata", "paper trading", BLOCCO_SPY, verdetto="BOCCIATA")
    _strategia(tmp_path, "oraria", "da rivedere", BLOCCO_SPY.replace("ticker: SPY", "ticker: SPY\nbarre: ora"))
    trade = tmp_path / "idee" / "trade"
    trade.mkdir(parents=True)
    (trade / "kss.md").write_text("# KSS\nFamiglia: trade · Stato: nuova\n\n```paper\nticker: AAA\nlato: long\n"
                                  "stop: 1\nobiettivo: 100000\nscadenza: 2027-06-30\n```\n", encoding="utf-8")
    (trade / "vecchio.md").write_text("# V\nStato: scartata\n\n```paper\nticker: AAA\n```\n", encoding="utf-8")
    (tmp_path / "dati" / "backtest").mkdir(parents=True)
    (tmp_path / "dati" / "backtest" / "spy.json").write_text(json.dumps(
        {"scelte_walk_forward": [{"parametri": {"veloce": 5, "lenta": 30}},
                                 {"parametri": {"veloce": 10, "lenta": 30}}]}), encoding="utf-8")
    return tmp_path, csv


def test_leghe_promosse_da_rivedere_e_trade(desk):
    radice, _ = desk
    c = paper.candidate(radice)
    assert {k: v[0] for k, v in c.items()} == {"multi": "promosse", "spy": "promosse", "solo-motore": "da_rivedere",
                                               "kss": "trade"}


def test_parametri_fissati_al_primo_giorno_e_risultato_senza_look_ahead(desk):
    radice, csv = desk
    config = carica_config()
    e0 = paper.esegui(config, date(2026, 11, 2), csv)
    spy0 = next(x for x in e0["strategie"] if x["nome"] == "spy")
    assert spy0["parametri"] == {"veloce": 10, "lenta": 30} and spy0["dal"] == "2026-11-02"
    assert spy0["giorni"] == 0 and spy0["valore"] == 1000
    e1 = paper.esegui(config, date(2026, 12, 11), csv)
    spy = next(x for x in e1["strategie"] if x["nome"] == "spy")
    assert spy["dal"] == "2026-11-02" and spy["giorni"] > 20
    # stesso numero dal motore del backtest sullo stesso tratto
    c = bt.storico_csv(csv / "SPY.csv")
    s = bt.leggi_strategia(BLOCCO_SPY)
    r, _ = bt.rendimenti(c, s, {"veloce": 10, "lenta": 30})
    atteso = 1000 * float((1 + r[r.index > pd.Timestamp("2026-11-02")]).prod())
    assert spy["valore"] == pytest.approx(atteso, abs=0.01)
    multi = next(x for x in e1["strategie"] if x["nome"] == "multi")
    assert "errore" not in multi and multi["giorni"] > 20
    md = (radice / "dati" / "paper" / "ultimo.md").read_text(encoding="utf-8")
    assert md.startswith("## Campionato di paper trading") and "### Trade del desk" in md
    assert spy["sharpe"] is not None and "contro_compra_e_tieni" in spy
    assert [x["lega"] for x in e1["strategie"]] == sorted([x["lega"] for x in e1["strategie"]],
                                                         key=list(paper.LEGHE).index)


def test_sospesa_quando_perde_la_promozione_e_risultato_congelato(desk):
    radice, csv = desk
    config = carica_config()
    paper.esegui(config, date(2026, 11, 2), csv)
    _strategia(radice, "spy", "scartata", BLOCCO_SPY, verdetto="BOCCIATA")
    paper.esegui(config, date(2026, 11, 20), csv)
    e = paper.esegui(config, date(2026, 12, 11), csv)
    spy = next(x for x in e["strategie"] if x["nome"] == "spy")
    assert spy["stato"] == "sospesa" and spy["sospesa_il"] == "2026-11-20"
    assert spy["ultimo_prezzo_del"] == "2026-11-20"


def test_sezione_della_pagella_sostituita(desk, tmp_path):
    radice, csv = desk
    esito = paper.esegui(carica_config(), date(2026, 12, 11), csv)
    pagella = tmp_path / "pagella.md"
    pagella.write_text("# Pagella\n\n| Tesi | 1 | 2 | 3 |\n", encoding="utf-8")
    paper.in_pagella(pagella, esito)
    paper.in_pagella(pagella, esito)
    t = pagella.read_text(encoding="utf-8")
    assert t.count("## Campionato di paper trading") == 1 and t.startswith("# Pagella")
    assert t.count("|") == 5  # nessuna tabella nuova nella pagella


def test_cli(desk, capsys):
    from desk.cli import main

    _, csv = desk
    assert main(["paper", "--csv", str(csv), "--oggi", "2026-12-11"]) == 0
    assert "Campionato" in capsys.readouterr().out


def _px(valori, inizio="2026-11-02"):
    return pd.Series(valori, index=pd.bdate_range(inizio, periods=len(valori)), dtype=float)


def test_trade_limite_stop_obiettivo_e_decadenza():
    voce = {"dal": "2026-11-01"}
    t = paper.leggi_trade("```paper\nticker: X\nentrata: 9\nstop: 8\nobiettivo: 12\nvalida_giorni: 3\n```")
    # entra al limite 9 quando la chiusura scende a 8,9; esce all'obiettivo a 12
    e = paper.simula_trade(voce, t, _px([10, 8.9, 10, 12, 13]), date(2026, 12, 1))
    assert e["stato_trade"] == "chiuso" and e["motivo_uscita"] == "obiettivo" and e["entrata"] == 9
    atteso = 1000 * (8.9 / 9 - 0.001) * (10 / 8.9) * (12 / 10 - 0.001)
    assert e["valore"] == pytest.approx(atteso, abs=0.01)
    stop = paper.simula_trade(voce, t, _px([10, 8.9, 8.5, 7.9, 7]), date(2026, 12, 1))
    assert stop["motivo_uscita"] == "stop" and stop["valore"] < 1000
    mai = paper.simula_trade(voce, t, _px([10, 10, 10, 10]), date(2026, 12, 1))
    assert mai["stato_trade"] == "decaduto" and mai["valore"] == 1000
    corto = paper.leggi_trade("```paper\nticker: X\nlato: short\ncosti_bps: 0\n```")
    e = paper.simula_trade(voce, corto, _px([10, 9, 8]), date(2026, 12, 1))
    assert e["rendimento"] == pytest.approx((1 + 0.1) * (1 + 1 / 9) - 1)
    with pytest.raises(ValueError):
        paper.leggi_trade("```paper\nticker: X\nleva: 3\n```")


def test_cambio_di_lega_tiene_la_storia(desk):
    radice, csv = desk
    config = carica_config()
    paper.esegui(config, date(2026, 11, 2), csv)
    _strategia(radice, "solo-motore", "promossa → paper trading", BLOCCO_SPY)
    paper.esegui(config, date(2026, 11, 20), csv)
    reg = json.loads((radice / "dati" / "paper" / "registro.json").read_text(encoding="utf-8"))
    assert reg["solo-motore"]["lega"] == "promosse" and reg["solo-motore"]["dal"] == "2026-11-02"


def test_portafoglio_di_strategie_in_gara(desk):
    radice, csv = desk
    blocco = ("```backtest\ncomponenti: [spy.md, multi.md]\nregola: rischio_pari\n"
              "parametri: {vol_finestra: 20, ribilancio: 5}\ncosti_bps: 5\n```")
    _strategia(radice, "combo", "promossa → paper trading", blocco)
    assert paper.candidate(radice)["combo"][0] == "promosse"
    config = carica_config()
    paper.esegui(config, date(2026, 11, 2), csv)
    e = paper.esegui(config, date(2026, 12, 11), csv)
    combo = next(x for x in e["strategie"] if x["nome"] == "combo")
    assert "errore" not in combo, combo.get("errore")
    assert combo["parametri"]["componenti"]["spy"] == {"veloce": 10, "lenta": 30}
    assert combo["parametri"]["pesi"] == {"vol_finestra": 20, "ribilancio": 5}
    assert combo["giorni"] > 20 and combo["regola"] == "portafoglio rischio_pari"
    assert "spy" in combo["posizione_attuale"] and "%" in combo["posizione_attuale"]


def test_descrizione_tiene_i_punti_dei_ticker():
    assert paper._descrivi(pd.Series({"EXV1.DE": 1 / 3, "SPY": -0.5})) == "lungo EXV1.DE 33%, corto SPY 50%"


def test_coppia_in_gara_come_trade_sullo_spread(desk):
    radice, csv = desk
    (radice / "idee" / "trade" / "coppia.md").write_text(
        "# Coppia\nFamiglia: trade · Stato: nuova\n\n```paper\nticker: AAA\ncoppia: BBB\nbeta: 0.8\nlato: long\n"
        "stop: 50\nobiettivo: 1000\nscadenza: 2027-06-30\ncosti_bps: 20\n```\n", encoding="utf-8")
    config = carica_config()
    paper.esegui(config, date(2026, 11, 2), csv)
    e = paper.esegui(config, date(2026, 12, 11), csv)
    x = next(s for s in e["strategie"] if s["nome"] == "coppia")
    assert "errore" not in x and x["ticker"] == "AAA/BBB" and x["regola"] == "coppia long"
    a, b = bt.storico_csv(csv / "AAA.csv"), bt.storico_csv(csv / "BBB.csv")
    s = paper.serie_coppia(a, b, 0.8, "2026-11-02")
    assert x["ultimo_prezzo"] == pytest.approx(float(s.iloc[-1]))
    with pytest.raises(ValueError):
        paper.leggi_trade("```paper\nticker: AAA\ncoppia: BBB\n```")


def test_solo_trade_non_tocca_ultimo_e_scrive_trade(desk):
    """B-124: dal container si rifà solo la lega «trade del desk», senza sovrascrivere il campionato pubblico."""
    radice, csv = desk
    config = carica_config()
    cartella = radice / "dati" / "paper"
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "ultimo.md").write_text("campionato dal repo pubblico\n", encoding="utf-8")
    e = paper.esegui(config, date(2026, 12, 11), csv, leghe=("trade",))
    assert [x["lega"] for x in e["strategie"]] == ["trade"] and e["strategie"][0]["nome"] == "kss"
    assert (cartella / "ultimo.md").read_text(encoding="utf-8") == "campionato dal repo pubblico\n"
    md = (cartella / "trade.md").read_text(encoding="utf-8")
    assert "### Trade del desk" in md and "kss" in md
    assert json.loads((cartella / "trade.json").read_text(encoding="utf-8"))["data"] == "2026-12-11"


def test_cli_solo_trade(desk, capsys):
    from desk.cli import main

    radice, csv = desk
    assert main(["paper", "--csv", str(csv), "--oggi", "2026-12-11", "--solo-trade"]) == 0
    assert "kss" in capsys.readouterr().out and not (radice / "dati" / "paper" / "ultimo.md").exists()


def test_colonna_con_i_costi_della_mappa_e_segno_non_comprabile(desk):
    """24/12: accanto al risultato del paper, lo stesso con l'andata e ritorno della mappa sull'ordine vero; il
    rendimento del paper non cambia. TQQQ (ETF USA a leva) è segnato come non comprabile da un conto UE."""
    radice, csv = desk
    leva = BLOCCO_SPY.replace("ticker: SPY", "ticker: TQQQ")
    _strategia(radice, "leva", "promossa → paper trading", leva)
    src = pd.read_csv(csv / "SPY.csv")
    src.to_csv(csv / "TQQQ.csv", index=False)
    blocco = ("```backtest\ncomponenti: [spy.md, leva.md]\nregola: rischio_pari\n"
              "parametri: {vol_finestra: 20, ribilancio: 5}\ncosti_bps: 5\n```")
    _strategia(radice, "combo", "promossa → paper trading", blocco)
    config = carica_config()
    paper.esegui(config, date(2026, 11, 2), csv)
    e = paper.esegui(config, date(2026, 12, 11), csv)
    per = {x["nome"]: x for x in e["strategie"]}
    spy, multi, leva, combo = per["spy"], per["multi"], per["leva"], per["combo"]
    assert spy["trade"] > 0 and not spy["non_comprabile_ue"]
    # SPY a 1.000 € si compra come S&P 500 UCITS su Xetra: (2,19/1000 + 1 pb) × 2 = 0,458% a giro contro 0,20% della scheda
    cm = spy["costi_mappa"]
    assert cm["gambe"] == 1 and cm["ordine_eur"] == 1000
    assert cm["andata_ritorno_mappa"] == pytest.approx(2 * (2.19 / 1000 + 0.0001))
    assert spy["rendimento_costi_mappa"] == pytest.approx(
        spy["rendimento"] - spy["trade"] * (cm["andata_ritorno_mappa"] - 0.002))
    assert multi["costi_mappa"]["gambe"] == 2 and multi["costi_mappa"]["ordine_eur"] == 500
    assert leva["non_comprabile_ue"] and leva["costi_mappa"]["non_comprabili_ue"] == ["TQQQ"]
    assert leva.get("rendimento_costi_mappa") is None
    assert combo["non_comprabile_ue"] and combo["costi_mappa"]["non_comprabili_ue"] == ["TQQQ"]
    assert combo["rendimento_costi_mappa"] < combo["rendimento"]
    md = (radice / "dati" / "paper" / "ultimo.md").read_text(encoding="utf-8")
    assert "| Con i costi della mappa |" in md
    riga_leva = next(r for r in md.splitlines() if r.startswith("|") and "| leva" in r)
    assert "⛔ *non comprabile da un conto UE* (TQQQ: versione comprabile con QQQ3" in riga_leva and "| n.d. |" in riga_leva
    assert "non è replicabile così com'è" in md


def test_trade_su_un_contratto_preciso(desk, tmp_path):
    """Il continuo di Yahoo cambia scadenza da solo: con `contratto` il trade si misura su una scadenza sola."""
    blocco = "```paper\nticker: HG=F\ncontratto: {}\nlato: short\nscadenza: {}\n```"
    t = paper.leggi_trade(blocco.format("HGH27.CMX", "2027-02-19"))
    assert paper.simbolo_prezzi(t) == "HGH27.CMX" and paper.simbolo_prezzi({"ticker": "HG=F"}) == "HG=F"
    for contratto, scadenza in (("GCH27.CMX", "2027-02-19"),   # un altro future
                                ("HGH27", "2027-02-19"),       # manca la borsa
                                ("HGH27.CMX", "2027-03-05")):  # già in consegna prima della fine del trade
        with pytest.raises(ValueError):
            paper.leggi_trade(blocco.format(contratto, scadenza))
    energia = "```paper\nticker: CL=F\ncontratto: {}\nscadenza: 2027-02-26\n```"
    with pytest.raises(ValueError):  # il petrolio di marzo scade a febbraio
        paper.leggi_trade(energia.format("CLH27.NYM"))
    assert paper.leggi_trade(energia.format("CLJ27.NYM"))["contratto"] == "CLJ27.NYM"
    with pytest.raises(ValueError):  # il contratto vale solo per un future continuo
        paper.leggi_trade("```paper\nticker: TLT\ncontratto: HGH27.CMX\n```")

    radice, csv = desk
    (radice / "idee" / "trade" / "rame.md").write_text(
        "# Rame\nFamiglia: macro · Stato: nuova\n\n" + blocco.format("HGH27.CMX", "2027-02-19") + "\n", encoding="utf-8")
    giorni = pd.bdate_range("2026-11-30", "2026-12-11")
    for nome, valore in (("HG=F", 5.0), ("HGH27.CMX", 5.5)):
        pd.DataFrame({"Date": giorni, "Close": valore}).to_csv(csv / f"{nome}.csv", index=False)
    assert "HGH27.CMX" in paper.simboli_trade(radice) and "HG=F" not in paper.simboli_trade(radice)
    cfg = carica_config(radice)
    paper.esegui(cfg, date(2026, 12, 8), csv, leghe=("trade",))
    rame = next(x for x in paper.esegui(cfg, date(2026, 12, 11), csv, leghe=("trade",))["strategie"] if x["nome"] == "rame")
    assert rame["ultimo_prezzo"] == 5.5 and rame["ticker"] == "HGH27.CMX"
