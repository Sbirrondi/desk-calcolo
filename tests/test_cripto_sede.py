"""Vendite forzate sui prezzi di Kraken: prezzi finti, senza rete."""
import pandas as pd
import pytest

from desk import cripto_sede as c


def test_gettoni_solo_perpetui_in_dollari_senza_valute_e_azioni():
    mercati = ["PF_XBTUSD", "PF_ETHUSD", "PF_EURUSD", "PF_PAXGUSD", "PI_XBTUSD", "FF_XBTUSD_261225", "PF_TSLAXUSD"]
    assert c.gettoni(mercati, {"TSLAX"}) == ["ETH", "XBT"]


def test_tabella_volume_in_dollari_e_niente_dopo_la_fine():
    g = [pd.Timestamp("2026-11-29"), pd.Timestamp("2026-11-30"), pd.Timestamp("2026-12-01")]
    k = c.tabella([{"time": int(x.timestamp() * 1000), "open": "10", "high": "11", "low": "9", "close": "10.5", "volume": 100} for x in g])
    assert list(k.index) == g[:2] and k["valore"].iloc[0] == pytest.approx(1050)


def test_tabella_vuota():
    assert c.tabella([]).empty


def riga(giorno, posto, netto):
    return {"giorno": str(giorno.date()), "uscita": str((giorno + pd.Timedelta(days=2)).date()), "posto": posto, "chiusa_per": "tempo",
            "netto": netto, "netto_costi_doppi": netto - c.COSTO}


def storia(netto, passo=7):
    giorni = [*pd.date_range("2023-01-06", "2026-11-20", freq=f"{passo}D")]
    if pd.Timestamp(c.CROLLO) not in giorni:
        giorni.append(pd.Timestamp(c.CROLLO))
    return [riga(g, p, netto + 0.002 * (p % 3)) for g in giorni for p in (1, 2, 3, 4)]


def test_guadagno_regolare_resta_su_carta_e_non_da_replicare():
    s = c.giudizio(storia(0.05), "2023-01-01")
    assert s["esito"] == "da seguire su carta" and s["crollo_10_ottobre_2025"]["ordini"] == 4


def test_guadagno_sotto_la_soglia_chiude():
    s = c.giudizio(storia(0.005), "2023-01-01")
    assert s["esito"] == "chiusa" and any("medio" in m for m in s["motivi"])


def test_senza_ordini_nel_giorno_del_crollo_chiude():
    s = c.giudizio([r for r in storia(0.05) if r["giorno"] != c.CROLLO], "2023-01-01")
    assert s["esito"] == "chiusa" and any(c.CROLLO in m for m in s["motivi"])


def test_pochi_ordini_non_decidibile():
    assert c.giudizio(storia(0.05)[:40], "2023-01-01")["esito"] == "non decidibile"
