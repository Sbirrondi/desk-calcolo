"""Motore dati del mattino nel repo pubblico e ritorno nel privato (dati finti, senza rete)."""

import json
from datetime import date

from desk import mattino_pubblico as mp
from desk.config import Config


def _cfg(tmp_path):
    return Config(radice=tmp_path, dati={})


def test_giro_scrive_indice_e_calendario_anche_se_un_passo_cade(tmp_path):
    cfg = _cfg(tmp_path)

    def buono(c):
        d = c.cartella_dati / "fx"
        d.mkdir(parents=True, exist_ok=True)
        (d / "ultimo.md").write_text("# FX", encoding="utf-8")
        (d / "2026-12-20.json").write_text("{}", encoding="utf-8")
        (d / "2026-12-21.json").write_text("{}", encoding="utf-8")

    def rotto(c):
        raise RuntimeError("FRED 403")

    cal = {"AAA": {"Earnings Date": [date(2027, 2, 10)]}, "BBB": {"Earnings Date": [date(2027, 6, 1)]}}
    esito = mp.giro(cfg, date(2026, 12, 21), simboli=["AAA", "BBB", "^VIX", "EURUSD=X"],
                    passi=[("fx", buono), ("macro", rotto)],
                    trimestrali=lambda s: {k: v for k, v in cal.items() if k in s}, http=lambda u: b"[]")
    assert esito["errori"]["macro"].startswith("RuntimeError")
    assert "dati/fx/ultimo.md" in esito["file"] and "dati/fx/2026-12-21.json" in esito["file"]
    assert "dati/fx/2026-12-20.json" not in esito["file"]
    c = json.loads((tmp_path / "dati/calendario/2026-12-21.json").read_text())
    assert [r["ticker"] for r in c["trimestrali"]] == ["AAA"]  # entro 90 giorni
    assert json.loads((tmp_path / mp.INDICE).read_text())["file"] == esito["file"]


def test_importa_scrive_solo_percorsi_sicuri(tmp_path):
    cfg = _cfg(tmp_path)
    file = {mp.INDICE: json.dumps({"data": "2026-12-21", "file": ["dati/macro/ultimo.md", "../segreti.txt",
                                                                    "dati/portafoglio/x.json"]}).encode(),
            "dati/macro/ultimo.md": b"# Macro"}
    esito = mp.importa(cfg, base="", http=lambda u: file[u])
    assert esito["scritti"] == ["dati/macro/ultimo.md"] and len(esito["saltati"]) == 2
    assert (tmp_path / "dati/macro/ultimo.md").read_text() == "# Macro"
    assert esito["corse"] == 0 and (tmp_path / "dati/indice-hub.json").is_file()  # B-166: nessuna corsa, indice vuoto


def test_rifinisci_rimette_le_etichette_del_calendario(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    d = tmp_path / "dati" / "calendario"
    d.mkdir(parents=True)
    (d / "2026-12-21.json").write_text(json.dumps({"data": "2026-12-21", "macro": [], "errori": {}, "trimestrali": [
        {"ticker": "AAA", "giorno": "2027-01-10", "nel_book": False, "con_tesi": False}]}), encoding="utf-8")
    import desk.alternativi as alt
    monkeypatch.setattr(alt, "universo", lambda c: {"book": ["AAA"], "tesi": [], "tutti": ["AAA"], "usa": ["AAA"]})
    assert mp.rifinisci(cfg) == ["etichette del calendario"]
    r = json.loads((d / "2026-12-21.json").read_text())["trimestrali"][0]
    assert r["nel_book"] is True and (d / "ultimo.md").is_file()


def test_rifinisci_mette_le_etichette_alle_stime(tmp_path, monkeypatch):
    from desk import stime
    import desk.alternativi as alt
    cfg = _cfg(tmp_path)
    foto = {"+1y": {"eps": {"oggi": 12.0, "7": 11.0, "30": 10.0, "90": 10.0}, "alzate": 5, "tagliate": 0}}
    stime.raccogli(cfg, date(2026, 12, 22), ["AAA"], lambda t: foto)
    monkeypatch.setattr(alt, "universo", lambda c: {"book": ["AAA"], "tesi": []})
    assert "etichette delle stime" in mp.rifinisci(cfg)
    e = json.loads((tmp_path / "dati/stime/ultimo.json").read_text())
    assert e["righe_brief"] and e["righe_brief"][0].startswith("AAA") and mp._sicuro("dati/stime/ultimo.json")


def test_rifinisci_mette_le_idee_sul_conto_ue(tmp_path, monkeypatch):
    """Le idee arrivano dal pubblico senza conto: il privato aggiunge strumento, leva e perdita (PR 359)."""
    import yaml
    from desk import agente_fx, agente_materie
    md = lambda a: "\n".join(agente_fx.riga_ue(i) for i in a["idee"])  # noqa: E731
    monkeypatch.setattr(agente_fx, "in_markdown", md)
    monkeypatch.setattr(agente_materie, "in_markdown", md)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "strumenti_ue_macro.yaml").write_text(yaml.safe_dump({"strumenti": {
        "EURGBP=X": [{"nome": "spot EUR.GBP", "tipo": "spot"}],
        "GC=F": [{"nome": "MGC", "tipo": "future", "unita": 10}, {"nome": "1OZ", "tipo": "future", "unita": 1}]}}))
    cfg = Config(radice=tmp_path, dati={"conto_ue": {"capitale_eur": 14000, "leva_max": 2.0,
                                                    "file_strumenti": "config/strumenti_ue_macro.yaml"},
                                        "agente_fx": {"perdita_max_idea_eur": 400},
                                        "agente_materie": {"perdita_max_idea_eur": 400}})
    coppie = {"USD": {"valore": 1.07}, "GBP": {"coppia": "EURGBP", "valore": 0.8374, "tasso_eur": {"valore": 2.45},
                                               "tasso_valuta": {"valore": 4.0}, "vol_3m": 3.2}}
    fx = {"data": "2026-12-22", "coppie": coppie, "cftc": {}, "scenari": [], "book": None, "errori": {},
          "parametri": {"stop_deviazioni_mensili": 1.5}, "differenziale_2a": None,
          "idee": [{"id": "x", "coppia": "EURGBP", "ticker": "EURGBP=X", "tipo": "tendenza con carry", "lato": "short",
                    "ingresso": 0.8374, "data_prezzo": "2026-12-22", "stop": 0.8476, "stop_pct": 1.22,
                    "obiettivo": 0.817, "obiettivo_pct": 2.44, "scadenza": "2027-02-20", "nozionale_eur": None,
                    "motivi": ["m"], "invalidazione": "i"}]}
    mat = {"data": "2026-12-22", "materie": {}, "rapporti": {}, "curve": {}, "tassi": {}, "legami": {}, "errori": {},
           "parametri": {"stop_deviazioni_mensili": 1.5},
           "idee": [{"id": "y", "chiave": "gc", "nome": "oro", "ticker": "GC=F", "tipo": "tendenza", "lato": "short",
                     "unita": "%", "ingresso": 3634.6, "stop": 4045.31, "obiettivo": 2813.18, "stop_pct": 11.3,
                     "stop_pp": None, "scadenza": "2027-02-20", "nozionale_eur": None, "motivi": ["m"],
                     "invalidazione": "i"}]}
    for cart, e in (("fx", fx), ("materie", mat)):
        (tmp_path / "dati" / cart).mkdir(parents=True)
        (tmp_path / "dati" / cart / "ultimo.json").write_text(json.dumps(e))
    fatti = mp.rifinisci(cfg)
    assert "idee FX sul conto UE" in fatti and "idee materie sul conto UE" in fatti
    assert "taglia delle idee FX" in fatti and "taglia delle idee materie" in fatti
    e = json.loads((tmp_path / "dati/fx/ultimo.json").read_text())
    assert e["parametri"]["perdita_max_idea_eur"] == 400
    assert "nozionale da 32.800 € a 28.000 €" in e["idee"][0]["ue"]["avvisi"][0]
    i = json.loads((tmp_path / "dati/fx/ultimo.json").read_text())["idee"][0]
    assert i["nozionale_eur"] == 28000 and i["ue"]["carry_broker_pp"] < 0
    assert "Da un conto UE" in (tmp_path / "dati/fx/ultimo.md").read_text()
    o = json.loads((tmp_path / "dati/materie/2026-12-22.json").read_text())["idee"][0]
    assert o["ue"]["strumento"] == "1OZ" and "1OZ" in (tmp_path / "dati/materie/ultimo.md").read_text()
    assert mp.rifinisci(cfg) == []  # la seconda volta non rifà nulla


def _saltati(tmp_path, pubblici, guasti=()):
    import urllib.error
    d = tmp_path / "dati" / "stime"
    d.mkdir(parents=True)
    for g in ("2026-12-25", "2026-12-26"):
        (d / f"{g}.json").write_text('{"mio": 1}', encoding="utf-8")
    (d / "2026-12-30.json").write_text('{"oggi": 1}', encoding="utf-8")
    (d / "ultimo.json").write_text('{"oggi": 1}', encoding="utf-8")
    chiesti = []

    def http(u):
        chiesti.append(u)
        if u in guasti:
            raise urllib.error.HTTPError(u, 503, "giù", None, None)
        if u not in pubblici:
            raise urllib.error.HTTPError(u, 404, "non c'è", None, None)
        return json.dumps(pubblici[u]).encode()

    ind = {"file": ["dati/stime/ultimo.json", "dati/stime/2026-12-30.json", "dati/macro/2026-12-30.json", "../x/2026-12-30.json"]}
    return mp.giorni_saltati(_cfg(tmp_path), ind, "", http), d, chiesti


def test_giorni_saltati_tornano_senza_toccare_quello_che_c_e(tmp_path):
    """B-322: 28 e 29 nel pubblico, 27 assente."""
    pubblici = {f"dati/stime/2026-12-{g}.json": {"data": f"2026-12-{g}"} for g in ("26", "28", "29")}
    (esito, errori), d, chiesti = _saltati(tmp_path, pubblici)
    assert esito == {"ripresi": {"2026-12-28": ["stime"], "2026-12-29": ["stime"]}, "persi": ["2026-12-27"]}
    assert not errori and len(chiesti) == 3  # né i giorni già scritti né la cartella senza archivio
    r = json.loads((d / "2026-12-28.json").read_text())
    assert r["data"] == "2026-12-28" and r["recuperato_il"]
    assert (d / "2026-12-26.json").read_text() == '{"mio": 1}' and (d / "ultimo.json").read_text() == '{"oggi": 1}'
    assert not (tmp_path / "dati" / "istantanee").exists() and not (tmp_path / "dati" / "macro").exists()
    assert mp.saltati_md(esito) == "Giorni saltati: tornati 28/12 (1 cartella), 29/12 (1 cartella); assenti anche nel pubblico 27/12"


def test_giorni_saltati_un_guasto_di_rete_non_e_un_giorno_perso(tmp_path):
    (esito, errori), _, _ = _saltati(tmp_path, {"dati/stime/2026-12-29.json": {}}, ("dati/stime/2026-12-28.json",))
    assert esito["persi"] == ["2026-12-27"] and errori == {"stime del 2026-12-28": "HTTP 503"}
    # la domenica senza dati non si ripete ogni mattina, un feriale perso sì
    assert mp.saltati_md({"ripresi": {}, "persi": ["2026-12-27"]}) == ""
    assert "28/12" in mp.saltati_md({"ripresi": {}, "persi": ["2026-12-28"]})
