"""B-206: guida dei ricavi dagli 8-K contro il consenso dello stesso periodo (dati finti, niente rete)."""

import json
from datetime import date

import pytest

from desk import guida_ricavi as gr
from desk import stime
from desk.config import Config

OGGI = date(2026, 12, 22)
SOUN = ("Third quarter revenue was $45.1 million. The Company now expects full year 2026 revenue to be in a range of "
        "$250 million to $260 million. For 2027, the Company expects revenue between $350 million and $400 million.")


def _sub(depositi, annuali=("2025-12-31",)):
    """depositi: (data, accesso) degli 8-K dei conti; annuali: chiusure degli esercizi già depositati."""
    righe = [("8-K", a, d, "2.02,9.01", "") for d, a in depositi] + [("10-K", f"k{x}", x, "", x) for x in annuali]
    f, a, d, v, r = zip(*righe)
    return {"filings": {"recent": {"form": f, "accessionNumber": a, "filingDate": d, "items": v, "reportDate": r,
                                   "primaryDocument": [""] * len(f)}}}


def test_legge_tutte_le_forchette_con_il_loro_periodo():
    v = gr.forchette(SOUN)
    assert [(x["periodo"], x["basso"], x["alto"]) for x in v] == [
        ("full year 2026", 250e6, 260e6), ("2027", 350e6, 400e6)]


@pytest.mark.parametrize("testo", [
    "We expect cloud revenue of $100 million to $110 million for the full year 2026.",              # un segmento
    "For 2026 we expect revenue growth and adjusted EBITDA of $100 million to $110 million.",       # non sono ricavi
    "Revenue for the full year 2025 was $120 million.",                                             # consuntivo
])
def test_non_scambia_altro_per_guida_dei_ricavi(testo):
    assert gr.forchette(testo) == []


def test_piu_o_meno_in_percento_in_valore_e_ordine_inverso():
    [a] = gr.forchette("Outlook for the fourth quarter of fiscal 2027: revenue is expected to be $100.0 billion, "
                       "plus or minus 2%.")
    assert (a["basso"], a["alto"], a["periodo"]) == (98e9, 102e9, "fourth quarter of fiscal 2027")
    [b] = gr.forchette("Guidance for the second quarter of 2027: Revenue $68.0 billion ± $1.5 billion")
    assert (b["basso"], b["alto"]) == (66.5e9, 69.5e9)
    [c] = gr.forchette("We expect to generate $480 to $500 million in revenue for full year 2026.")
    assert (c["basso"], c["alto"]) == (480e6, 500e6)


def test_periodo_della_guida_nei_periodi_del_consenso():
    d, fine = date(2026, 11, 5), date(2025, 12, 31)
    assert gr.periodo_yahoo("full year 2026", d, fine) == "0y"
    assert gr.periodo_yahoo("2027", d, fine) == "+1y"
    assert gr.periodo_yahoo("2028", d, fine) is None
    assert gr.periodo_yahoo("full year", d, fine) == "0y"
    assert gr.periodo_yahoo("fourth quarter of 2026", d, fine) == "0q"
    assert gr.periodo_yahoo("third quarter", d, fine) is None      # il trimestre appena chiuso
    # Micron: esercizio chiuso ad agosto, conti del primo trimestre a dicembre
    assert gr.periodo_yahoo("second quarter of 2027", date(2026, 12, 17), date(2026, 8, 27)) == "0q"
    # chiusura a fine gennaio: chi lo chiama 2026 e chi 2027, quindi con l'anno scritto non si confronta
    assert gr.periodo_yahoo("fiscal 2027", date(2026, 11, 18), date(2026, 1, 25)) is None
    assert gr.periodo_yahoo("fourth quarter", date(2026, 11, 18), date(2026, 1, 25)) == "0q"
    # 52/53 settimane: l'esercizio chiuso il 3/1/2026 è il 2025
    assert gr.periodo_yahoo("full year 2026", d, date(2026, 1, 3)) == "0y"


def test_tra_i_conti_annuali_e_il_10k_non_si_confronta():
    sub = _sub([("2027-02-10", "a1")])
    assert gr.fine_esercizio(sub, date(2027, 2, 12)) is None        # il consenso potrebbe non essere ancora passato oltre
    sub = _sub([("2027-02-10", "a1")], ("2025-12-31", "2026-12-31"))
    assert gr.fine_esercizio(sub, date(2027, 2, 25)) == date(2026, 12, 31)
    assert gr.fine_esercizio(_sub([("2026-11-05", "a1")], ()), OGGI) is None


def _foto(anno=250e6, dopo=270e6, valuta="USD"):
    return {"0y": {"ricavi": anno, "valuta": valuta}, "+1y": {"ricavi": dopo, "valuta": valuta}}


GUIDA = {"data": "2026-11-05", "fonte": "u", "voci": [
    {"periodo": "full year 2026", "yahoo": "0y", "basso": 250e6, "alto": 260e6},
    {"periodo": "2027", "yahoo": "+1y", "basso": 350e6, "alto": 400e6}]}


def test_consenso_fuori_dalla_forchetta_oltre_il_cinque_per_cento():
    [f] = gr.fuori_guida(GUIDA, _foto(), OGGI)
    assert (f["yahoo"], f["consenso"], f["scarto_pct"], f["da_verificare"]) == ("+1y", 270e6, -22.9, False)
    assert gr.fuori_guida(GUIDA, _foto(dopo=335e6), OGGI) == []         # −4,3%: dentro la tolleranza
    assert gr.fuori_guida(GUIDA, _foto(dopo=430e6), OGGI)[0]["scarto_pct"] == 7.5
    assert gr.fuori_guida(GUIDA, _foto(valuta="EUR"), OGGI) == []       # valute diverse
    assert gr.fuori_guida(GUIDA, _foto(dopo=0.0), OGGI) == []
    assert gr.fuori_guida(GUIDA, _foto(dopo=100e6), OGGI)[0]["da_verificare"]  # scarto enorme: forse è letta male
    assert gr.fuori_guida(GUIDA, _foto(), date(2026, 11, 6)) == []      # il giorno dopo i conti le stime si muovono
    assert gr.fuori_guida(None, _foto(), OGGI) == []


def _http(chiamate, testo=SOUN):
    def http(url):
        chiamate.append(url)
        if url.endswith("company_tickers.json"):
            return json.dumps({"0": {"ticker": "SOUN", "cik_str": 7}, "1": {"ticker": "ZZZ", "cik_str": 8}}).encode()
        if "submissions" in url:
            if "0000000008" in url:
                raise OSError("giù")
            return json.dumps(_sub([("2026-11-05", "0001-26-000010")])).encode()
        if url.endswith("index.json"):
            return json.dumps({"directory": {"item": [{"name": "ex99-1.htm"}]}}).encode()
        return testo.encode()
    return http


def test_guida_vecchia_non_si_confronta():
    assert gr.fuori_guida(GUIDA, _foto(), date(2027, 1, 24)) and gr.fuori_guida(GUIDA, _foto(), date(2027, 1, 25)) == []


def _cfg(tmp_path):
    return Config(radice=tmp_path, dati={})


def test_lettura_dalla_sec_con_memoria_del_comunicato(tmp_path):
    cfg, chiamate = _cfg(tmp_path), []
    e = gr.raccogli(cfg, OGGI, ["SOUN", "ZZZ", "MC.PA", "^VIX"], _http(chiamate))
    assert list(e["titoli"]) == ["SOUN"] and "ZZZ" in e["errori"]
    assert [v["yahoo"] for v in e["titoli"]["SOUN"]["voci"]] == ["0y", "+1y"]
    prima = len([c for c in chiamate if "Archives" in c])
    gr.raccogli(cfg, OGGI, ["SOUN"], _http(chiamate))                  # stesso comunicato: non si riscarica
    assert len([c for c in chiamate if "Archives" in c]) == prima
    with pytest.raises(ValueError):
        gr.raccogli(cfg, OGGI, ["ZZZ"], _http([]))
    assert "SOUN" in gr.leggi(cfg)                                     # un giro fallito non cancella l'ultimo buono


NOTA = """
- {ticker: SOUN, data: 2026-11-05, esercizio_chiuso: 2025-12-31, nota: analisi/x.md,
   voci: [{periodo: "2027", basso: 350, alto: 400, avvertenza: "con LivePerson"}]}
"""


def _note(tmp_path, testo):
    f = tmp_path / "dati/guida_ricavi/note.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(testo, encoding="utf-8")


def test_vince_la_guida_piu_recente_e_a_parita_quella_scritta_a_mano(tmp_path):
    cfg = _cfg(tmp_path)
    gr.raccogli(cfg, OGGI, ["SOUN"], _http([]))
    _note(tmp_path, NOTA)
    assert gr.leggi(cfg)["SOUN"]["fonte"] == "analisi/x.md"
    _note(tmp_path, NOTA.replace("2026-11-05", "2026-08-05"))
    assert gr.leggi(cfg)["SOUN"]["fonte"].startswith("https://www.sec.gov")


@pytest.mark.parametrize("vecchio,nuovo", [("basso: 350", "basso: 450"), ('"2027"', '"2031"'), ("nota:", "fonti:")])
def test_nota_sbagliata_si_ferma(tmp_path, vecchio, nuovo):
    _note(tmp_path, NOTA.replace(vecchio, nuovo))
    with pytest.raises((ValueError, KeyError)):
        gr.leggi(_cfg(tmp_path))


def test_le_note_vere_del_desk_si_leggono():
    from pathlib import Path

    radice = Path(__file__).resolve().parents[1]
    for t, n in gr._da_note(radice / "dati/guida_ricavi/note.yaml").items():
        assert (radice / n["fonte"]).is_file(), t


def test_marcatura_nelle_stime_e_tavola(tmp_path):
    cfg = _cfg(tmp_path)
    stime.raccogli(cfg, OGGI, ["SOUN", "ALTRO"], lambda t: _foto())
    _note(tmp_path, NOTA)
    e = stime.etichetta(cfg, {"book": [], "tesi": []})
    per = {r["ticker"]: r["fuori_guida"] for r in e["righe"]}
    assert per["SOUN"][0]["scarto_pct"] == -22.9 and per["ALTRO"] == []
    md = (tmp_path / "dati/stime/ultimo.md").read_text(encoding="utf-8")
    assert "## Fuori dalla guida" in md and "SOUN: ricavi attesi 2027 a 270 M$" in md
    assert "350-400 M$" in md and "-22,9% dal bordo; con LivePerson" in md
    tavola = (tmp_path / "dati/guida_ricavi/ultimo.md").read_text(encoding="utf-8")
    assert "| SOUN | 2027 | 350-400 | 270 | -22,9% | **fuori** (con LivePerson) | 05/11/2026 |" in tavola


def test_senza_guide_le_stime_restano_com_erano(tmp_path):
    cfg = _cfg(tmp_path)
    stime.raccogli(cfg, OGGI, ["SOUN"], lambda t: _foto())
    e = stime.etichetta(cfg, {"book": [], "tesi": []})
    assert e["righe"][0]["fuori_guida"] == [] and "Fuori dalla guida" not in stime.in_markdown(e)
    assert not (tmp_path / "dati/guida_ricavi").exists()


def test_comando_stampa_la_tavola(tmp_path, capsys):
    from desk.cli import _cmd_guida_ricavi

    class Args:
        sec = False
    cfg = _cfg(tmp_path)
    assert _cmd_guida_ricavi(Args, cfg) == 1
    stime.raccogli(cfg, OGGI, ["SOUN"], lambda t: _foto())
    _note(tmp_path, NOTA)
    assert _cmd_guida_ricavi(Args, cfg) == 0 and "| SOUN | 2027 |" in capsys.readouterr().out
