"""B-120: posizionamento CFTC su indici e Treasury, offline (file TFF finto)."""

import json
from datetime import date, timedelta

from desk import cftc_mercati as cm
from desk.cftc_tff import leggi_cftc


def _righe(netti: list[float], oi=1_000_000, gestori=100_000):
    d0 = date(2024, 1, 2)
    return [{"report_date_as_yyyy_mm_dd": (d0 + timedelta(weeks=k)).isoformat() + "T00:00:00.000",
             "open_interest_all": str(oi), "lev_money_positions_long": str(max(n, 0)),
             "lev_money_positions_short": str(max(-n, 0)), "asset_mgr_positions_long": str(gestori),
             "asset_mgr_positions_short": "0"} for k, n in enumerate(netti)][::-1]  # Socrata: più recente prima


def test_affollato_e_righe_del_brief():
    es = leggi_cftc(_righe([k * 1000 for k in range(160)]))  # massimo storico all'ultima settimana
    zn = leggi_cftc(_righe([-300_000 + (k % 7) * 1000 for k in range(160)]))  # corto per costruzione, nella media
    e = cm.calcola({"ES": es, "ZN": zn})
    c = {x["sigla"]: x for x in e["contratti"]}
    assert c["ES"]["affollato"] == "lungo" and c["ES"]["percentile"] == 100 and c["ES"]["settimane"] == 156
    assert c["ZN"]["affollato"] is None and c["ZN"]["leva_pct_oi"] < 0 and c["ZN"]["gestori_pct_oi"] == 10.0
    assert e["affollati"] == ["ES"] and e["rapporto"] == es[-1]["giorno"]
    r = cm.righe_brief(e)
    assert len(r) == 1 and r[0].startswith("**CFTC S&P 500 (E-mini)**: fondi a leva lungo affollati (+15,9%")
    assert "| Treasury 10 anni |" in cm.in_markdown(e)


def test_pubblico_scrive_e_privato_legge(tmp_path):
    def http(url):
        if "13874A" in url:
            return json.dumps(_righe([k * 1000 for k in range(160)])).encode()
        raise OSError("rete")
    f = cm.aggiorna_pubblico(http, tmp_path)
    d = json.loads(f.read_text())
    assert [c["sigla"] for c in d["contratti"]] == ["ES"] and "ZN" in d["errori"]

    class Cfg:
        cartella_dati = tmp_path / "dati"
    e = cm.raccogli(Cfg(), http=lambda url: f.read_bytes())
    assert e["righe_brief"] and (tmp_path / "dati" / "cftc_mercati" / "ultimo.md").exists()
    e2 = cm.raccogli(Cfg(), http=lambda url: (_ for _ in ()).throw(OSError("404")), scrivi=False)
    assert e2["errore"] and e2["contratti"] == []
