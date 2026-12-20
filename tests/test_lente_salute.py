"""B-051. Prezzi e cambi costruiti a mano, nessuna rete."""

import re
from datetime import date

import pandas as pd
import pytest

from desk import cli, lente_salute as lente
from desk.config import Config


def _serie(prima=100., dopo=100., barre=253):
    indice = pd.bdate_range(end="2026-12-18", periods=barre)
    return pd.Series([prima] * (barre - 1) + [dopo], index=indice, dtype=float)


def test_forza_relativa_in_euro_contro_entrambi_i_riferimenti():
    prezzi = {"XBI": _serie(100, 120), "EXV4.DE": _serie(100, 110), "EURUSD=X": _serie(1, 1.2),
              "SPY": _serie(100, 90), "^STOXX": _serie(100, 110)}
    esito = lente.misura(prezzi, date(2026, 12, 19))
    xbi = esito["titoli"]["XBI"]
    assert xbi["euro"] == pytest.approx(100.)
    assert esito["titoli"]["EXV4.DE"]["euro"] == 110.
    for n in (20, 60, 120):
        assert xbi["SPY"][n] == pytest.approx(1 / .75 - 1)
        assert xbi["^STOXX"][n] == pytest.approx(1 / 1.1 - 1)
        assert esito["titoli"]["EXV4.DE"]["SPY"][n] == pytest.approx(1.1 / .75 - 1)
        assert esito["titoli"]["EXV4.DE"]["^STOXX"][n] == pytest.approx(0)


def test_farmaceutiche_pence_franchi_corone_dispersione_e_distanza_dal_massimo():
    prezzi = {"GSK.L": _serie(1600, 1200), "AZN.L": _serie(8000, 8000), "EURGBP=X": _serie(.8, .8),
              "NOVO-B.CO": _serie(75, 75), "EURDKK=X": _serie(7.5, 7.5), "SAN.PA": _serie(20, 25),
              "NOVN.SW": _serie(90, 90), "ROG.SW": _serie(270, 270), "EURCHF=X": _serie(.9, .9)}
    esito = lente.misura(prezzi, date(2026, 12, 19))
    t = esito["titoli"]
    assert [t[k]["euro"] for k in lente.FARMACI] == pytest.approx([10., 300., 100., 25., 15., 100.])
    assert t["GSK.L"]["dal_massimo"] == pytest.approx(-.25)
    assert t["SAN.PA"]["dal_massimo"] == pytest.approx(0.)
    assert esito["dispersione"][60] == pytest.approx((2 * .25**2 / 6)**.5)


def test_rapporto_biotech_su_date_comuni_e_taglio_senza_dati_futuri():
    prezzi = {"XBI": _serie(100, 120), "IBB": _serie(200, 200), "EURUSD=X": _serie(1, 1.2)}
    prezzi["XBI"].loc[pd.Timestamp("2026-12-21")] = 990
    prezzi["IBB"] = prezzi["IBB"].drop(prezzi["IBB"].index[-10])
    esito = lente.misura(prezzi, date(2026, 12, 19))
    assert esito["rapporto"] == pytest.approx(.6)
    assert esito["variazione"][20] == pytest.approx(.2)
    assert esito["dispersione"][20] is None


def test_cambio_invalido_o_assente_non_diventa_parita_o_valore_futuro():
    prezzi = {"XBI": _serie(100, 120), "SAN.PA": _serie(), "NOVN.SW": _serie(), "SPY": _serie(),
              "EURUSD=X": _serie(0, 1.2), "^STOXX": _serie(barre=20)}
    convertite = lente.in_euro(prezzi)
    assert "NOVN.SW" not in convertite
    assert len(convertite["XBI"]) == 1
    esito = lente.misura(prezzi, date(2026, 12, 19))
    assert esito["titoli"]["SAN.PA"]["SPY"][20] is None
    assert esito["titoli"]["SAN.PA"]["^STOXX"][20] is None
    assert esito["titoli"]["XBI"]["dal_massimo"] is None
    assert esito["rapporto"] is None


def test_cli_senza_rete_e_report_anche_se_un_titolo_manca(tmp_path, monkeypatch, capsys):
    prezzi = {s: _serie(100., 101.) for s in lente.SIMBOLI if s != "IBB"}
    monkeypatch.setattr(cli, "carica_config", lambda: Config(tmp_path))
    monkeypatch.setattr(lente, "scarica", lambda oggi: prezzi)
    monkeypatch.setattr(lente, "date", type("Oggi", (date,), {"today": lambda: date(2026, 12, 19)}))
    percorso = tmp_path / "dati" / "settori" / "salute.md"
    assert cli.main(["lente-salute", "--prova"]) == 0
    assert not percorso.exists()
    capsys.readouterr()
    assert cli.main(["lente-salute"]) == 0
    testo = percorso.read_text()
    assert capsys.readouterr().out == testo
    assert all(t in testo for t in (*lente.ETF, *lente.FARMACI, "2026-12-18", "STOXX 600", "SPY"))
    assert "XBI/IBB" in testo and "n.d." in testo and not re.search(r"\bnan\b", testo.lower())


def test_assenza_di_dati_non_cancella_ultimo_report(tmp_path):
    config = Config(tmp_path)
    file = config.cartella_dati / "settori" / "salute.md"
    file.parent.mkdir(parents=True)
    file.write_text("testo di ieri")
    with pytest.raises(ValueError):
        lente.esegui(config, date(2026, 12, 19), {"SPY": _serie(), "EURUSD=X": _serie()})
    assert file.read_text() == "testo di ieri"


def test_seduta_in_corso_storico_scaduto_e_massimo_su_252_chiusure():
    sanofi = _serie(100., 90.)
    sanofi.iloc[0] = 1000.  # fuori dalla finestra del massimo
    sanofi.loc[pd.Timestamp("2026-12-21")] = 110.
    prezzi = {"SAN.PA": sanofi, "^STOXX": _serie(), "EXV4.DE": _serie().iloc[:-9]}
    dati = lente.misura(prezzi, date(2026, 12, 21))
    assert dati["al"] == date(2026, 12, 18)
    assert dati["titoli"]["SAN.PA"]["dal_massimo"] == pytest.approx(-.10)
    assert "EXV4.DE" in dati["mancanti"]
    with pytest.raises(ValueError, match="recenti"):
        lente.misura(prezzi, date(2027, 1, 21))


def test_forza_relativa_rispetta_la_durata_effettiva():
    s = _serie()
    s.iloc[-21], s.iloc[-61], s.iloc[-121] = 50., 80., 200.
    prezzi = {"EXV4.DE": s, "^STOXX": _serie()}
    dati = lente.misura(prezzi, date(2026, 12, 19))
    assert dati["titoli"]["EXV4.DE"]["^STOXX"] == pytest.approx({20: 1., 60: .25, 120: -.5})


def test_roche_serie_sostitutiva_dichiarata_senza_unire_le_due_storie(monkeypatch):
    oggi = date(2026, 12, 19)
    prezzi = {"ROG.SW": _serie(800., 805.).iloc[:-10], "ROP.SW": _serie(360., 396., 30),
              "NOVN.SW": _serie(90., 90.), "EURCHF=X": _serie(.9, .9), "^STOXX": _serie()}
    monkeypatch.setattr(lente, "prezzi_yahoo", lambda titoli, inizio: {t: prezzi[t] for t in titoli if t in prezzi})
    dati = lente.misura(lente.scarica(oggi), oggi)
    voce = dati["titoli"]["ROG.SW"]
    assert voce["euro"] == pytest.approx(440.)
    assert voce["^STOXX"][20] == pytest.approx(.1)
    assert voce["^STOXX"][60] is None
    assert voce["dal_massimo"] is None
    assert dati["n_farmaci"] == 2
    testo = lente.in_markdown(dati)
    assert "ROP.SW" in testo and "ROG.SW" in testo and "Roche" in testo


def test_roche_preferisce_il_simbolo_richiesto_e_lo_conta_una_sola_volta():
    prezzi = {"ROG.SW": _serie(270., 270.), "ROP.SW": _serie(350., 360.),
              "NOVN.SW": _serie(90., 90.), "EURCHF=X": _serie(.9, .9)}
    dati = lente.misura(prezzi, date(2026, 12, 19))
    assert dati["titoli"]["ROG.SW"]["euro"] == pytest.approx(300.)
    assert dati["n_farmaci"] == 2
    assert "ROP.SW" not in lente.in_markdown(dati)
