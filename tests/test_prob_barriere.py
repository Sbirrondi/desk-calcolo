"""Probabilità con stop, obiettivo e scadenza (22/12/2026): casi limite noti, nessuna rete."""

from desk.prob_barriere import probabilita, sedute_tra, vol_storica


def test_senza_tempo_ritrova_la_regola_vecchia():
    p = probabilita(100, 90, 120, 20, 100000)
    assert abs(p["p_obiettivo"] - p["p_senza_tempo"]) < 0.002 and abs(p["p_senza_tempo"] - 0.366) < 0.001


def test_scadenza_vicina_e_obiettivo_lontano():
    # oro short del 21/12: obiettivo a -23% in 41 sedute con vol 30%: quasi mai, ma chiude spesso in guadagno
    p = probabilita(3634.6, 4045.31, 2813.18, 29.7, 41)
    assert p["p_obiettivo"] < 0.06 and 0.4 < p["p_successo"] < 0.5 and p["p_senza_tempo"] > 0.29


def test_simmetria_long_short_e_casi_non_validi():
    lo = probabilita(100, 95, 110, 25, 60)
    sh = probabilita(100, 100 / 0.95, 100 / 1.1, 25, 60)
    assert abs(lo["p_obiettivo"] - sh["p_obiettivo"]) < 1e-3
    assert probabilita(100, 105, 110, 25, 60) is None and probabilita(100, 95, 110, 0, 60) is None
    assert probabilita(100, 95, 110, 25, 0)["p_obiettivo"] == 0.0


def test_vol_e_sedute():
    ch = {f"2026-01-{d:02d}": 100 * (1.01 if d % 2 else 1.0) for d in range(1, 31)}
    assert vol_storica(ch) > 0 and vol_storica(ch, "2026-01-05") is None
    assert sedute_tra("2026-12-21", "2027-02-19") == 41
