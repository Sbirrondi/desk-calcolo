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
