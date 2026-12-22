"""B-174. Flussi degli ETF dai file delle quote, dati finti."""

import io
import json
from datetime import date

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from desk import flussi_etf as fe

G = pd.bdate_range("2025-01-01", periods=400)


def _xlsx(righe):
    wb = Workbook()
    for r in [("Fund Name:", "Finto"), ("Ticker Symbol:", "SPY"), (None,),
              ("Date", "NAV", "Shares Outstanding", "Total Net Assets"), *righe, (None, None), ("Nota legale",)]:
        wb.active.append(r)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _df(quote, nav=100.0):
    return pd.DataFrame({"nav": nav, "quote": quote}, index=G[:len(quote)]).astype(float)


def test_due_giorni_di_quote_danno_il_flusso():
    df = fe.leggi_spdr(_xlsx([("21-Dec-2026", 102.0, 1050000.0, 1), ("18-Dec-2026", 100.0, "1,000,000", 1),
                              ("17-Dec-2026", 99.0, "-", "-"), ("16-Dec-2026", 0.0, 0.0, 0.0)]))
    assert list(df.index) == [pd.Timestamp("2026-12-18"), pd.Timestamp("2026-12-21")]
    assert fe.flussi(df).iloc[-1] == pytest.approx(5.0)


def test_un_frazionamento_non_e_un_flusso():
    df = _df([1000, 1000, 2020, 2020])
    df["nav"] = [100.0, 100.0, 50.0, 50.0]
    assert fe.flussi(df).tolist()[1:] == pytest.approx([0, 1.0, 0])
    assert fe.rendimenti(df).tolist() == pytest.approx([0, 0, 0, 0])
    crollo = _df([1000, 1000])
    crollo["nav"] = [100.0, 65.0]                       # crollo vero, quote ferme: non è un frazionamento
    assert fe.rendimenti(crollo).iloc[-1] == pytest.approx(-0.35)


def test_una_riga_sbagliata_sparisce_un_flusso_vero_resta():
    assert fe.pulisci(_df([1000, 1001, 700, 1003, 1003])).index.tolist() == [G[0], G[1], G[3], G[4]]
    assert len(fe.pulisci(_df([1000, 1001, 1100, 1100, 1000]))) == 5
    assert len(fe.pulisci(_df([1000, 1001, 1100]))) == 3


def _rumore(n=400):
    return 1e6 * np.cumprod(1 + np.random.default_rng(3).normal(0, 0.001, n))


def test_entrate_forti_segnalate_una_volta_sola():
    q = _rumore()
    q[-1] *= 1.05
    df = _df(q)
    v = fe.valuta({"SPY": df}, G[-1].date())
    assert v["fondi"]["SPY"]["giudizio"] == "entrate forti" and v["fondi"]["SPY"]["z"] > 2
    assert v["fondi"]["SPY"]["flusso_5g_mld"] == pytest.approx(0.0048, abs=0.006)
    assert len(v["per_il_brief"]) == 1 and "SPY" in v["per_il_brief"][0]
    import re
    assert not re.search(r"\d\.\d", v["per_il_brief"][0]), "decimali con la virgola nei testi per il PM"
    assert not re.search(r"\d\.\d", fe.in_markdown(v).split("## Per il brief")[0].split("|---|")[1])
    dopo = pd.concat([df, pd.DataFrame({"nav": 100.0, "quote": q[-1]}, index=[G[-1] + pd.offsets.BDay()])])
    w = fe.valuta({"SPY": dopo}, dopo.index[-1].date())  # il giorno dopo è lo stesso episodio
    assert w["fondi"]["SPY"]["giudizio"] == "entrate forti" and w["per_il_brief"] == []


def test_al_massimo_due_righe_le_piu_forti():
    tab = {}
    for t, salto in (("SPY", 1.02), ("GLD", 1.05), ("JNK", 1.03)):
        q = _rumore()
        q[-1] *= salto
        tab[t] = _df(q)
    righe = fe.valuta(tab, G[-1].date())["per_il_brief"]
    assert ["GLD" in righe[0], "JNK" in righe[1], len(righe)] == [True, True, 2]


def test_file_fermo_niente_brief_e_storia_corta():
    q = _rumore()
    q[-1] *= 1.05
    v = fe.valuta({"SPY": _df(q)}, (G[-1] + pd.Timedelta(days=10)).date())
    assert v["fondi"]["SPY"]["indietro"] and v["per_il_brief"] == []
    assert fe.valuta({"SPY": _df(q[:50])}, G[49].date())["fondi"]["SPY"]["giudizio"] == "storia corta"


def test_la_misura_non_guarda_avanti():
    df = _df(_rumore())
    pd.testing.assert_frame_equal(fe.misura(df).iloc[:300], fe.misura(df.iloc[:300]))


def test_resa_dopo_un_estremo_dalla_seduta_seguente():
    df = _df(np.full(100, 1e6))
    df.iloc[31:, 0] = 110.0                              # il salto cade tra il dato (30) e la prima seduta utile (31)
    z = pd.Series(0.0, index=df.index)
    z.iloc[30] = z.iloc[33] = 3.0                        # un episodio solo
    d = fe.dopo_estremi(df, z)
    assert d["entrate"] == {"casi": 1, "media": 0.0} and d["uscite"]["casi"] == 0


def test_raccogli_archivia_e_un_fondo_mancante_non_ferma_gli_altri(tmp_path):
    class C:
        cartella_dati = tmp_path
    righe = [(g.strftime("%d-%b-%Y"), 100.0, 1e6 + i, 1) for i, g in enumerate(G[:30])]

    def http(url):
        if "gld" in url:
            raise OSError("404")
        return _xlsx(righe[5:] if giro else righe)
    giro = 0
    fe.raccogli(C, http=http, oggi=G[29].date(), elenco=["SPY", "GLD"])
    giro = 1                                             # il file si accorcia: l'archivio conserva i giorni vecchi
    q = fe.raccogli(C, http=http, oggi=G[29].date(), elenco=["SPY", "GLD"])
    assert list(q["fondi"]) == ["SPY"] and "GLD" in q["errori"]
    assert len(pd.read_csv(tmp_path / "flussi_etf/storico/SPY.csv")) == 30
    assert json.loads((tmp_path / "flussi_etf/ultimo.json").read_text())["data"] == G[29].date().isoformat()
    assert "GLD" in (tmp_path / "flussi_etf/ultimo.md").read_text()
    with pytest.raises(ValueError):
        fe.raccogli(C, http=lambda u: b"", oggi=date(2026, 1, 1), elenco=["XLK"])
