"""B-265: fondamentali di tutti i titoli dal repo pubblico (dati finti, senza rete)."""

import json
from datetime import date

import pytest

from desk import fondamentali as fo
from desk.config import Config

OGGI = date(2026, 12, 24)
INFO = {"shortName": "Aaa Inc", "sector": "Technology", "industry": "Semiconductors", "quoteType": "EQUITY",
        "currency": "USD", "trailingPE": 20.0, "marketCap": float("nan"), "forwardPE": "Infinity"}


def _cfg(tmp_path):
    return Config(radice=tmp_path, dati={})


def test_raccogli_una_scheda_per_titolo_e_niente_indici_e_cambi(tmp_path):
    info = {"AAA": INFO, "SPY": {"shortName": "SPDR", "quoteType": "ETF"}, "CCC": {}}
    esito = fo.raccogli(_cfg(tmp_path), OGGI, ["AAA", "SPY", "CCC", "^VIX", "EURUSD=X", "BTC-USD"], info.__getitem__)
    assert list(esito["schede"]) == ["AAA", "SPY"]  # l'ETF tiene nome e tipo, la valutazione lo salta da sé
    s = esito["schede"]["AAA"]
    assert s["nome"] == "Aaa Inc" and s["settore"] == "Technology" and s["data"] == "2026-12-24"
    assert "capitalizzazione" not in s and "pe_forward" not in s and "prezzi" not in s
    assert json.loads((tmp_path / "dati/fondamentali/ultimo.json").read_text())["schede"] == esito["schede"]


def test_chi_non_risponde_tiene_la_scheda_di_prima_con_la_sua_data(tmp_path):
    cfg = _cfg(tmp_path)
    fo.raccogli(cfg, date(2026, 12, 23), ["AAA", "BBB"], lambda t: INFO)

    def oggi(t):
        if t == "BBB":
            raise RuntimeError("429")
        return INFO

    esito = fo.raccogli(cfg, OGGI, ["AAA", "BBB"], oggi)
    assert esito["schede"]["AAA"]["data"] == "2026-12-24" and esito["schede"]["BBB"]["data"] == "2026-12-23"
    assert "429" in esito["errori"]["BBB"]


def test_se_non_risponde_nessuno_resta_il_file_buono(tmp_path):
    cfg = _cfg(tmp_path)
    fo.raccogli(cfg, date(2026, 12, 23), ["AAA"], lambda t: INFO)

    def rotto(t):
        raise RuntimeError("403")

    with pytest.raises(ValueError):
        fo.raccogli(cfg, OGGI, ["AAA"], rotto)
    assert json.loads((tmp_path / "dati/fondamentali/ultimo.json").read_text())["data"] == "2026-12-23"
