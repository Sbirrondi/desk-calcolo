import numpy as np
import pandas as pd
import pytest

from desk import backtest as bt
from desk import combinata as cb


def _flusso(seme, vol, n=252 * 6, deriva=0.0006):
    rng = np.random.default_rng(seme)
    return pd.Series(rng.normal(deriva * vol / 0.01, vol, n), index=pd.bdate_range("2015-01-01", periods=n))


def test_rischio_pari_pesa_di_piu_la_strategia_tranquilla_senza_look_ahead():
    r = pd.DataFrame({"calma": _flusso(1, 0.005), "nervosa": _flusso(2, 0.02)})
    w = cb.pesi(r, "rischio_pari", 60, 1)
    assert w["calma"].dropna().mean() > 0.7
    # il peso di oggi non dipende dal rendimento di oggi
    r2 = r.copy()
    r2.iloc[300, 0] = 0.5
    assert w.iloc[300].equals(cb.pesi(r2, "rischio_pari", 60, 1).iloc[300])
    assert np.allclose(w.dropna().sum(axis=1), 1)


def test_esame_della_combinata_e_lettura_del_blocco():
    flussi = {"a": (_flusso(3, 0.01), 40, [0.5, 0.6]), "b": (_flusso(4, 0.01), 30, [0.4])}
    s = bt.leggi_strategia("```backtest\ncomponenti: [a.md, b.md]\nregola: rischio_pari\n```")
    assert isinstance(s, cb.StrategiaCombinata)
    e = cb.esamina_combinata(s, flussi, tentativi_desk=50)
    assert e["fuori_campione"]["trade"] == 70 and e["tentativi"] == 50
    assert set(e["fuori_campione"]["pesi_medi"]) == {"a", "b"}
    assert "Componenti a pesi uguali" in bt.sezione(e, pd.Timestamp("2026-12-13").date())
    with pytest.raises(ValueError):
        bt.leggi_strategia("```backtest\ncomponenti: [a.md]\n```")


def test_combinata_da_file_con_csv(tmp_path, monkeypatch):
    from desk.cli import main

    cartella = tmp_path / "idee" / "strategie"
    cartella.mkdir(parents=True)
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2012-01-02", periods=252 * 8)
    csv = tmp_path / "csv"
    csv.mkdir()
    for t in ("AAA", "BBB"):
        px = 100 * np.cumprod(1 + rng.normal(0.0004, 0.01, len(idx)))
        pd.DataFrame({"Date": idx, "Close": px}).to_csv(csv / f"{t}.csv", index=False)
    (cartella / "uno.md").write_text("```backtest\nticker: AAA\nregola: momento\nparametri: {finestra: 60, salto: 0}\n```")
    (cartella / "due.md").write_text("```backtest\nuniverso: [AAA, BBB]\nregola: tendenza\nparametri: {finestra: 60}\n```")
    f = cartella / "insieme.md"
    f.write_text("# Insieme\n\n```backtest\ncomponenti: [uno.md, due]\n```\n")
    monkeypatch.setenv("DESK_RADICE", str(tmp_path))
    assert main(["backtest", str(f), "--csv", str(csv)]) == 0
    assert "Componenti a pesi uguali" in f.read_text(encoding="utf-8")
    assert cb.tentativi_del_desk(cartella) == 2


def test_rischio_pari_non_da_tutto_a_chi_e_stato_fermo():
    import numpy as np
    import pandas as pd

    from desk.combinata import pesi

    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2015-01-01", periods=900)
    attiva = rng.normal(0, 0.01, 900)
    ferma = rng.normal(0, 0.02, 900)
    ferma[400:700] = 0.0  # a lungo in liquidità, poi rientra
    w = pesi(pd.DataFrame({"a": attiva, "b": ferma}, index=idx), "rischio_pari", vol_finestra=250, ribilancio=1)
    assert w["b"].iloc[690:710].max() < 0.7


def test_i_rendimenti_del_fine_settimana_finiscono_nel_lunedi():
    """Le cripto girano anche sabato e domenica: prima del 22/12 quei rendimenti si buttavano via."""
    import pandas as pd

    from desk import combinata as cb

    giorni = pd.date_range("2024-01-05", "2024-01-09")  # ven, sab, dom, lun, mar
    r = pd.Series([0.01, 0.10, -0.05, 0.02, 0.0], index=giorni)
    f = cb.a_feriali(r)
    assert list(f.index.strftime("%a")) == ["Fri", "Mon", "Tue"]
    assert f.loc["2024-01-08"] == pytest.approx(1.10 * 0.95 * 1.02 - 1)
    assert cb.a_feriali(r[r.index.day_of_week < 5]).equals(r[r.index.day_of_week < 5])
