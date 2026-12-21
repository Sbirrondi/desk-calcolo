"""Barre (massimo, minimo, chiusura) del repo pubblico per la scheda tecnica (dati finti, senza rete)."""

from desk import mercato_pubblico as mp


def test_separa_barre_e_le_rilegge_come_yahoo():
    dati = mp.componi({"ISP.MI": {"chiusure": {"2026-12-17": 5.5, "2026-12-18": 5.6},
                                  "estremi": {"2026-12-17": [5.6, 5.4], "2026-12-18": [5.7, 5.5]}, "valuta": "EUR"},
                       "XXX": {"chiusure": {}, "errore": "nessun dato"}})
    chiusure, barre = mp.separa_barre(dati)
    assert "estremi" not in chiusure["simboli"]["ISP.MI"] and chiusure["simboli"]["ISP.MI"]["valuta"] == "EUR"
    assert barre["simboli"] == {"ISP.MI": {"2026-12-17": [5.6, 5.4, 5.5], "2026-12-18": [5.7, 5.5, 5.6]}}
    b = mp.barre_da_file(barre)("ISP.MI")
    assert list(b.columns) == ["high", "low", "close"] and b["close"].iloc[-1] == 5.6
    assert str(b.index[-1].date()) == "2026-12-18"
