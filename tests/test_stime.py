"""B-077: revisioni delle stime. Solo dati finti, nessuna rete."""
from __future__ import annotations

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from desk import stime

OGGI = date(2026, 12, 22)


def _foto(eps, ricavi=100.0, anno_fa=80.0, su=5, giu=1):
    """eps: [oggi, 7, 30, 60, 90 giorni fa] del prossimo anno."""
    chiavi = ["current", "7daysAgo", "30daysAgo", "60daysAgo", "90daysAgo"]
    return stime.fotografa(
        {"+1y": dict(zip(chiavi, eps))},
        {"+1y": {"upLast7days": 1, "upLast30days": su, "downLast7Days": 0, "downLast30days": giu}},
        {"+1y": {"avg": ricavi, "yearAgoRevenue": anno_fa, "numberOfAnalysts": 12, "currency": "USD"}})


def _config(tmp_path):
    return SimpleNamespace(radice=tmp_path, cartella_dati=tmp_path / "dati", dati={})


def _prezzi(tmp_path, serie):
    f = tmp_path / "dati" / "mercato" / "chiusure.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"simboli": {t: {"chiusure": c} for t, c in serie.items()}}), encoding="utf-8")


def test_revisione_utili_a_7_30_90_giorni():
    r = stime.riga("AAA", _foto([11.0, 10.5, 10.0, 9.0, 8.0]), {}, {}, OGGI)
    assert r["utili"] == {"7": 4.8, "30": 10.0, "90": 37.5}
    assert (r["alzate"], r["tagliate"]) == (5, 1)


def test_utili_negativi_perdita_che_si_riduce_e_una_revisione_in_su():
    r = stime.riga("AAA", _foto([-0.5, -0.5, -1.0, -1.0, -1.0]), {}, {}, OGGI)
    assert r["utili"]["30"] == 50.0 and r["in_perdita"] is True


def test_base_vicina_a_zero_o_mancante_non_da_percentuali():
    r = stime.riga("AAA", _foto([0.5, None, 0.01, 0.0, float("nan")]), {}, {}, OGGI)
    assert r["utili"] == {"7": None, "30": None, "90": None}


def test_ricavi_dall_archivio_due_giorni_di_stime():
    vecchia = {(OGGI - timedelta(days=31)).isoformat(): {"AAA": _foto([10] * 5, ricavi=100.0)}}
    r = stime.riga("AAA", _foto([10] * 5, ricavi=104.0), vecchia, {}, OGGI)
    assert r["ricavi"] == {"7": None, "30": 4.0, "90": None}


def test_ricavi_non_confrontati_quando_cambia_l_esercizio():
    """Yahoo sposta «+1y» all'esercizio dopo: la base dell'anno prima cambia e il confronto non vale."""
    vecchia = {(OGGI - timedelta(days=30)).isoformat(): {"AAA": _foto([10] * 5, ricavi=100.0, anno_fa=80.0)}}
    r = stime.riga("AAA", _foto([10] * 5, ricavi=125.0, anno_fa=100.0), vecchia, {}, OGGI)
    assert r["ricavi"]["30"] is None


def test_foto_troppo_lontana_dal_giorno_cercato_non_si_usa():
    vecchia = {(OGGI - timedelta(days=60)).isoformat(): {"AAA": _foto([10] * 5, ricavi=100.0)}}
    assert stime.riga("AAA", _foto([10] * 5, ricavi=110.0), vecchia, {}, OGGI)["ricavi"]["30"] is None


def test_mossa_del_prezzo_e_prezzo_vecchio():
    c = {"2026-11-20": 100.0, "2026-11-25": 105.0, "2026-12-21": 90.0}
    assert stime.mossa_prezzo(c, OGGI, 30) == -10.0
    assert stime.mossa_prezzo({"2026-10-01": 100.0, "2026-11-25": 90.0}, OGGI, 30) is None
    assert stime.mossa_prezzo({}, OGGI, 30) is None


def test_segnali_revisione_e_divergenza():
    prezzi = lambda fine: {"2026-11-20": 100.0, "2026-12-21": fine}  # noqa: E731
    giu = stime.riga("GIU", _foto([9.0, 9.5, 10.0, 10, 10], su=0, giu=6), {}, prezzi(112.0), OGGI)
    su = stime.riga("SUU", _foto([11.0, 10.5, 10.0, 10, 10], su=6, giu=0), {}, prezzi(88.0), OGGI)
    piatto = stime.riga("PIA", _foto([10.1, 10, 10, 10, 10]), {}, prezzi(101.0), OGGI)
    pochi = stime.riga("POC", _foto([12.0, 10, 10, 10, 10], su=1, giu=0), {}, prezzi(101.0), OGGI)
    s = {(x["ticker"], x["tipo"]) for x in stime.segnali([giu, su, piatto, pochi])}
    # con utili di pochi centesimi la sola percentuale inganna: nel messaggio ci sono i valori
    assert "da 10.00 a 9.00 per azione" in stime.segnali([giu])[0]["messaggio"]
    assert s == {("GIU", "revisione_giu"), ("GIU", "prezzo_su_stime_giu"),
                 ("SUU", "revisione_su"), ("SUU", "prezzo_giu_stime_su")}


def test_salto_enorme_da_verificare_e_fuori_dai_segnali():
    r = stime.riga("SPL", _foto([50.0, 10, 10, 10, 10], su=9, giu=0), {}, {}, OGGI)
    assert r["da_verificare"] is True and stime.segnali([r]) == []


def test_raccogli_scrive_archivio_salta_etf_e_segna_i_nuovi(tmp_path):
    c = _config(tmp_path)
    _prezzi(tmp_path, {"AAA": {"2026-11-20": 100.0, "2026-12-21": 120.0}})
    chiesti = []

    def scarica(t):
        chiesti.append(t)
        if t == "ROT":
            raise RuntimeError("429")
        return {} if t == "SPY" else _foto([9.0, 9.5, 10.0, 10, 10], su=0, giu=6)

    elenco = ["AAA", "SPY", "ROT", "^VIX", "EURUSD=X", "BTC-USD"]
    uno = stime.raccogli(c, OGGI - timedelta(days=1), elenco, scarica)
    due = stime.raccogli(c, OGGI, elenco, scarica)
    assert set(chiesti) == {"AAA", "SPY", "ROT"}
    assert due["senza_stime"] == ["SPY"] and "429" in due["errori"]["ROT"]
    assert all(s["nuovo"] for s in uno["segnali"]) and uno["segnali"]
    assert not any(s["nuovo"] for s in due["segnali"])
    d = tmp_path / "dati" / "stime"
    assert {f.name for f in d.iterdir()} == {"2026-12-21.json", "2026-12-22.json", "ultimo.json", "ultimo.md"}


def test_raccogli_senza_nessuna_stima_non_copre_l_ultimo_buono(tmp_path):
    c = _config(tmp_path)
    stime.raccogli(c, OGGI - timedelta(days=1), ["AAA"], lambda t: _foto([10] * 5))

    def giu(t):
        raise RuntimeError("Too Many Requests")
    with pytest.raises(ValueError, match="nessuna stima"):
        stime.raccogli(c, OGGI, ["AAA"], giu)
    assert json.loads((c.cartella_dati / "stime" / "ultimo.json").read_text())["data"] == "2026-12-21"


def test_etichette_e_righe_del_brief_solo_book_e_tesi_nuove(tmp_path):
    c = _config(tmp_path)
    _prezzi(tmp_path, {t: {"2026-11-20": 100.0, "2026-12-21": 120.0} for t in ("AAA", "BBB", "CCC")})
    stime.raccogli(c, OGGI, ["AAA", "BBB", "CCC"], lambda t: _foto([9.0, 9.5, 10.0, 10, 10], su=0, giu=6))
    e = stime.etichetta(c, {"book": ["BBB"], "tesi": ["CCC"]})
    assert [s["ticker"] for s in e["segnali"]][:2] == ["BBB", "BBB"]
    assert len(e["righe_brief"]) == 2 and "BBB" in e["righe_brief"][0] and "CCC" in e["righe_brief"][1]
    assert not any("AAA" in r for r in e["righe_brief"])
    md = (c.cartella_dati / "stime" / "ultimo.md").read_text()
    assert "## Per il brief" in md and "**[book]**" in md
    assert stime.etichetta(_config(tmp_path / "vuoto"), {"book": [], "tesi": []}) is None


# ---------------------------------------------------------------- B-182

def test_prezzo_a_30_giorni_dalla_media_della_finestra_non_da_un_minimo():
    """Il 20/11/2026 era un minimo dei miner: la partenza è la media delle chiusure tra 32 e 28 giorni fa."""
    c = {"2026-11-19": 6.48, "2026-11-20": 5.435, "2026-11-23": 6.20, "2026-11-24": 6.10, "2026-12-18": 7.84}
    oggi = date(2026, 12, 21)  # finestra 19/11-23/11
    base = (6.48 + 5.435 + 6.20) / 3
    assert stime.mossa_prezzo(c, oggi, 30) == round(100 * (7.84 - base) / base, 1)


def test_prezzo_senza_chiusure_nella_finestra_usa_l_ultima_prima():
    c = {"2026-11-01": 100.0, "2026-12-21": 110.0}
    assert stime.mossa_prezzo(c, OGGI, 30) == 10.0


def test_utile_quasi_zero_niente_percentuale_ma_variazione_in_valore():
    """CIFR 21/12: da 0,08 a 0,02 $ non è un −71%, sono 6 centesimi."""
    r = stime.riga("CIF", _foto([0.0233, 0.08, 0.08, 0.1, 0.29], su=1, giu=3), {}, {}, OGGI)
    assert r["utili"]["30"] is None
    assert r["utili_valore_30g"] == pytest.approx(-0.0567, abs=1e-4)
    assert stime.segnali([r]) == []


def test_taglio_forte_senza_revisioni_contate_da_verificare():
    """VCISY e WQEY 21/12: −12,5% e −26,7% senza nessun taglio contato da Yahoo."""
    vcisy = stime.riga("VCI", _foto([2.644, 3.022, 3.022, 3.022, 3.022], su=1, giu=0), {}, {}, OGGI)
    wqey = stime.riga("WQE", _foto([1.43, 1.95, 1.95, None, None], su=0, giu=0), {}, {}, OGGI)
    gilt = stime.riga("GIL", _foto([0.67, 0.767, 0.767, 0.767, 0.767], su=0, giu=3), {}, {}, OGGI)
    assert vcisy["da_verificare"] and wqey["da_verificare"]
    assert not gilt["da_verificare"]
    assert stime.segnali([vcisy, wqey]) == []
