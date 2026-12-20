"""Regola della settimana delle scadenze mensili (dati finti, senza rete)."""

import pandas as pd

from desk import portafogli as pf


def test_settimana_delle_scadenze():
    giorni = pd.bdate_range("2026-01-01", "2026-03-31")
    c = pd.DataFrame({"SPY": 100.0}, index=giorni)
    p = pf.settimana_scadenza(c, sedute=5)["SPY"]
    dentro = list(p[p > 0].index.strftime("%Y-%m-%d"))
    # terzi venerdì: 16/1, 20/2, 20/3/2026
    assert dentro[:5] == ["2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15", "2026-01-16"]
    assert "2026-02-20" in dentro and "2026-02-23" not in dentro and "2026-03-20" in dentro
    assert len(dentro) == 15 and p.max() == 1.0


def test_terzo_venerdi_quando_il_mese_inizia_di_venerdi():
    giorni = pd.bdate_range("2027-01-01", "2027-01-31")  # 1/1/2027 è venerdì: terzo venerdì 15/1
    p = pf.settimana_scadenza(pd.DataFrame({"SPY": 1.0}, index=giorni), sedute=1)["SPY"]
    assert list(p[p > 0].index.strftime("%Y-%m-%d")) == ["2027-01-15"]
