import pandas as pd
import pytest

from desk import piccoli_lotti as pl

G = pd.bdate_range("2026-01-01", periods=30)


def test_nominale_toglie_il_raggruppamento_successivo():
    c = pd.Series(6.8, index=G[:4])
    s = pd.Series({G[2]: 0.1})  # raggruppamento 1 a 10 dal terzo giorno
    n = pl.nominale(c, s)
    assert list(n.round(2)) == [0.68, 0.68, 6.8, 6.8]


def test_esito_in_contanti_con_tasse_e_ritenuta():
    p = pd.Series(2.0, index=G)
    e = pl.Evento("XX", str(G[20].date()), 2.5, 0.5)
    r = pl.esito(e, p, None, 5, capitale=1100)
    assert r["fatto"] and r["azioni"] == 99
    lordo = 99 * 0.5 - 1.0 - 0.001 * 198
    assert r["netto"] == pytest.approx(lordo * 0.74, abs=0.01)
    assert r["netto_ritenuta_persa"] == pytest.approx(r["netto"] - 0.15 * 99 * 2.5, abs=0.01)


def test_niente_acquisto_sopra_l_offerta_e_azioni_limitate_dal_capitale():
    p = pd.Series(8.0, index=G)
    assert not pl.esito(pl.Evento("XX", str(G[20].date()), 7.5, None), p, None, 5)["fatto"]
    caro = pd.Series(100.0, index=G)
    r = pl.esito(pl.Evento("YY", str(G[20].date()), 110.0, None), caro, None, 5, capitale=1100)
    assert r["azioni"] == 11


def test_scambio_vende_il_titolo_nuovo_e_non_ha_ritenuta():
    p = pd.Series(10.0, index=G)
    nuovo = pd.Series(2.5, index=G)
    e = pl.Evento("AA", str(G[20].date()), 4.6, 0.2, nuovo="BB")
    r = pl.esito(e, p, nuovo, 5, capitale=1100)
    assert r["offerta"] == pytest.approx(11.5) and r["ritenuta_15"] == 0
    assert r["netto"] == r["netto_ritenuta_persa"]


def test_sintesi_e_verdetto():
    righe = [{"fatto": True, "netto": 20.0, "netto_ritenuta_persa": -100.0, "ripartita": True}] * 20
    s = pl.sintesi(righe)
    assert s["netto_medio"] == 20 and pl.verdetto(s).startswith("passa")
    assert pl.verdetto(pl.sintesi(righe[:5])) == "eventi insufficienti"


def test_offerta_ritirata_si_vende_dopo_l_annuncio_e_conta_la_perdita():
    p = pd.Series(2.0, index=G)
    p.iloc[21:] = 1.5                      # il prezzo scende dopo il ritiro annunciato il giorno 20
    r = pl.esito(pl.Evento("ZZ", str(G[20].date()), 0.0, None, ritirata=True), p, None, 5, capitale=1100)
    assert r["fatto"] and r["ritirata"]
    assert r["netto"] == pytest.approx(99 * -0.5 - 2.0 - 0.001 * 198, abs=0.01)
