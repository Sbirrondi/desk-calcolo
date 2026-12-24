"""B-266: prospetti raccolti nel repo pubblico e usati dall'Hub quando Yahoo non risponde (dati finti, senza rete)."""

import json
from datetime import date

import pandas as pd
import pytest

from desk import bilanci as bi
from desk.config import Config

OGGI = date(2026, 12, 24)


def _cfg(p):
    return Config(radice=p, dati={})


def _dati(ricavi=100.0):
    anni, trim = pd.to_datetime(["2025-12-31", "2024-12-31"]), pd.to_datetime(["2026-09-30", "2026-06-30"])
    conto = pd.DataFrame([[ricavi, 80.0], [float("nan"), 1.5], [7.0, 7.0]],
                         index=["Total Revenue", "Diluted EPS", "Voce mai usata"], columns=anni)
    return {"income": conto, "balance": pd.DataFrame(), "cashflow": pd.DataFrame(),
            "q_income": conto.set_axis(trim, axis=1), "q_balance": pd.DataFrame(), "q_cashflow": pd.DataFrame(),
            "rev_est": pd.DataFrame({"growth": [0.2, 0.1]}, index=["0y", "+1y"])}


def test_raccoglie_e_rilegge_gli_stessi_numeri(tmp_path):
    esito = bi.raccogli(_cfg(tmp_path), OGGI, ["AAA", "^VIX", "BTC-USD"], lambda t: _dati())
    assert list(esito["titoli"]) == ["AAA"] and esito["titoli"]["AAA"]["raccolto"] == "2026-12-24"
    d = bi.leggi(tmp_path / "dati", "AAA")
    assert d["raccolto"] == "2026-12-24"
    assert d["income"].at["Total Revenue", pd.Timestamp("2025-12-31")] == 100
    assert pd.isna(d["income"].at["Diluted EPS", pd.Timestamp("2025-12-31")])      # manca, non zero
    assert "Voce mai usata" not in d["income"].index and d["balance"].empty
    assert list(d["q_income"].columns) == sorted(d["q_income"].columns)
    assert d["rev_est"].at["+1y", "growth"] == 0.1


def test_prima_i_mancanti_poi_i_piu_vecchi_e_mai_oltre_il_tetto(tmp_path):
    cfg = _cfg(tmp_path)
    bi.raccogli(cfg, date(2026, 12, 20), ["AAA"], lambda t: _dati())
    bi.raccogli(cfg, date(2026, 12, 21), ["AAA", "BBB"], lambda t: _dati(), massimo=0)
    chiesti = []

    def scarica(t):
        chiesti.append(t)
        return _dati()

    esito = bi.raccogli(cfg, OGGI, ["AAA", "BBB", "CCC"], scarica, massimo=1)
    assert chiesti == ["CCC", "AAA"]        # CCC manca (fuori dal tetto), AAA è il più vecchio dei già raccolti
    assert esito["titoli"]["BBB"]["raccolto"] == "2026-12-21"


def test_il_tempo_finisce_e_il_resto_aspetta_il_giorno_dopo(tmp_path):
    ore = iter([0, 1, 999, 999, 999])
    esito = bi.raccogli(_cfg(tmp_path), OGGI, ["AAA", "BBB"], lambda t: _dati(), tempo_s=60, orologio=lambda: next(ore))
    assert list(esito["titoli"]) == ["AAA"]


def test_chi_non_risponde_tiene_i_conti_di_prima(tmp_path):
    cfg = _cfg(tmp_path)
    bi.raccogli(cfg, date(2026, 12, 20), ["AAA", "BBB"], lambda t: _dati())

    def rotto(t):
        if t == "BBB":
            return {}
        raise RuntimeError("429")

    with pytest.raises(ValueError):         # nessuno ha risposto: il giro lo segna come errore
        bi.raccogli(cfg, OGGI, ["AAA", "BBB"], rotto)
    assert bi.leggi(tmp_path / "dati", "AAA")["raccolto"] == "2026-12-20"


def test_conti_uguali_il_file_non_si_riscrive(tmp_path):
    cfg = _cfg(tmp_path)
    bi.raccogli(cfg, date(2026, 12, 20), ["AAA"], lambda t: _dati())
    f = tmp_path / "dati/bilanci/AAA.json"
    prima = f.read_bytes()
    a = bi.raccogli(cfg, OGGI, ["AAA"], lambda t: _dati())["titoli"]["AAA"]
    assert f.read_bytes() == prima and a["raccolto"] == "2026-12-24"
    assert bi.raccogli(cfg, date(2026, 12, 25), ["AAA"], lambda t: _dati(120.0))["titoli"]["AAA"]["impronta"] != a["impronta"]


def test_importa_solo_i_titoli_cambiati(tmp_path):
    pub, priv = tmp_path / "pub", tmp_path / "priv"
    bi.raccogli(_cfg(pub), OGGI, ["AAA", "BRK-B"], lambda t: _dati())
    chiesti = []

    def http(u):
        chiesti.append(u)
        return (pub / u).read_bytes()

    assert bi.importa(_cfg(priv), "", http) == ["AAA", "BRK-B"]
    chiesti.clear()
    assert bi.importa(_cfg(priv), "", http) == [] and chiesti == ["dati/bilanci/indice.json"]
    bi.raccogli(_cfg(pub), date(2026, 12, 25), ["AAA", "BRK-B"], lambda t: _dati(130.0 if t == "AAA" else 100.0))
    assert bi.importa(_cfg(priv), "", http) == ["AAA"]
    assert bi.leggi(priv / "dati", "BRK-B")["raccolto"] == "2026-12-25"


def test_importa_salta_i_nomi_strani_e_i_file_che_non_arrivano(tmp_path):
    ind = {"data": "2026-12-24", "titoli": {"../x": {"raccolto": "2026-12-24", "impronta": "1"},
                                            "AAA": {"raccolto": "2026-12-24", "impronta": "2"}}}

    def http(u):
        if u.endswith("indice.json"):
            return json.dumps(ind).encode()
        raise OSError("404")

    assert bi.importa(_cfg(tmp_path), "", http) == []
    assert json.loads((tmp_path / "dati/bilanci/indice.json").read_text())["titoli"] == {}      # domani ci riprova


def test_un_etf_non_e_un_errore_e_si_riprova_dopo_un_mese(tmp_path):
    cfg, chiesti = _cfg(tmp_path), []

    def scarica(t):
        chiesti.append(t)
        return {}

    esito = bi.raccogli(cfg, OGGI, ["SPY"], scarica)
    assert esito["errori"] == {} and esito["vuoti"] == {"SPY": "2026-12-24"}
    bi.raccogli(cfg, date(2027, 1, 10), ["SPY"], scarica)
    assert len(chiesti) == 1
    bi.raccogli(cfg, date(2027, 1, 24), ["SPY"], scarica)
    assert len(chiesti) == 2
