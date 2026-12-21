"""B-173. Sensore delle aste dei Treasury, dati finti senza rete."""

import json
from datetime import date

import pytest

from desk import aste_treasury as at


def _asta(data, termine="10-Year", btc=2.5, alto=4.20, mediana=4.15, indiretti=65e9, diretti=15e9, dealer=20e9,
          tips="No", tipo="Note"):
    return {"cusip": "X", "securityType": tipo, "securityTerm": termine, "auctionDate": f"{data}T00:00:00",
            "highYield": f"{alto:.6f}", "averageMedianYield": f"{mediana:.6f}", "bidToCoverRatio": f"{btc:.6f}",
            "indirectBidderAccepted": str(int(indiretti)), "directBidderAccepted": str(int(diretti)),
            "primaryDealerAccepted": str(int(dealer)), "totalAccepted": str(int(indiretti + diretti + dealer)),
            "inflationIndexSecurity": tips}


def _storia(ultima):
    aste = [_asta(f"2026-{m:02d}-10", btc=2.5 + (0.05 if m % 2 else -0.05), alto=4.16 + (0.01 if m % 2 else 0),
                  dealer=20e9 + (1e9 if m % 2 else -1e9))
            for m in range(1, 12)]
    return aste + [ultima]


def test_legge_e_scarta_i_tips_e_le_righe_rotte():
    aste = at.leggi([_asta("2026-12-10"), _asta("2026-12-11", tips="Yes"), {"securityTerm": "10-Year"}])
    assert len(aste) == 1
    a = aste[0]
    assert a["termine"] == "10-Year" and a["data"] == "2026-12-10"
    assert a["dispersione_pb"] == pytest.approx(5.0)
    assert a["quota_dealer"] == pytest.approx(0.20)
    assert a["quota_indiretti"] == pytest.approx(0.65)


def test_asta_debole_segnalata_rispetto_alla_storia_della_stessa_scadenza():
    debole = _asta("2026-12-16", btc=2.1, dealer=32e9, indiretti=53e9)
    q = at.valuta(at.leggi(_storia(debole)), date(2026, 12, 18))
    v = q["scadenze"]["10-Year"]
    assert v["data"] == "2026-12-16" and v["giudizio"] == "debole"
    assert v["z_bid_to_cover"] < -1.5 and v["z_quota_dealer"] > 1.5
    assert q["per_il_brief"] and "10-Year" in q["per_il_brief"][0]


def test_asta_normale_e_asta_vecchia_non_vanno_nel_brief():
    q = at.valuta(at.leggi(_storia(_asta("2026-12-16"))), date(2026, 12, 18))
    assert q["scadenze"]["10-Year"]["giudizio"] == "normale" and q["per_il_brief"] == []
    q = at.valuta(at.leggi(_storia(_asta("2026-12-01", btc=2.0, dealer=35e9))), date(2026, 12, 18))
    assert q["per_il_brief"] == []  # più di 7 giorni fa


def test_scrive_json_e_markdown(tmp_path):
    q = at.valuta(at.leggi(_storia(_asta("2026-12-16", btc=2.1, dealer=32e9))), date(2026, 12, 18))
    at.scrivi(q, tmp_path)
    assert json.loads((tmp_path / "ultimo.json").read_text())["data"] == "2026-12-18"
    assert "10-Year" in (tmp_path / "ultimo.md").read_text()


def test_raccogli_con_riaperture_e_controllo(tmp_path):
    class C:
        cartella_dati = tmp_path
    riapertura = {**_asta("2026-12-16"), "securityTerm": "9-Year 11-Month", "originalSecurityTerm": "10-Year"}
    righe = _storia(riapertura)
    q = at.raccogli(C, http=lambda url: json.dumps(righe if "Note" in url and "treasurydirect" in url else []).encode(),
                    oggi=date(2026, 12, 18))
    assert q["scadenze"]["10-Year"]["data"] == "2026-12-16"
    assert q["controllo"]["righe_scaricate"] == 12 and q["controllo"]["aste_valide"] == 12
    with pytest.raises(ValueError):
        at.raccogli(C, http=lambda url: json.dumps([{"a": 1}]).encode(), oggi=date(2026, 12, 18))


def test_formato_fiscal_data():
    r = {"security_type": "Note", "security_term": "10-Year", "original_security_term": "10-Year",
         "auction_date": "2026-12-10", "high_yield": "4.200", "avg_med_yield": "4.150", "bid_to_cover_ratio": "2.50",
         "indirect_bidder_accepted": "65000000000", "primary_dealer_accepted": "20000000000",
         "total_accepted": "100000000000", "inflation_index_security": "No", "floating_rate": "No"}
    a = at.leggi([r, {**r, "inflation_index_security": "Yes"}, {**r, "high_yield": "null"}])
    assert len(a) == 1 and a[0]["quota_dealer"] == pytest.approx(0.20) and a[0]["dispersione_pb"] == pytest.approx(5)


def test_controllo_dice_se_la_fonte_e_indietro_o_se_scartiamo_righe_recenti(tmp_path):
    class C:
        cartella_dati = tmp_path
    righe = [r for r in _storia(_asta("2026-10-08")) if r["auctionDate"] < "2026-10-09"]
    rotta = {**_asta("2026-12-10"), "primaryDealerAccepted": "null"}
    q = at.raccogli(C, http=lambda url: json.dumps(righe + [rotta] if "Note" in url and "fiscaldata" in url else []).encode(),
                    oggi=date(2026, 12, 21))
    c = q["controllo"]
    assert c["ultima_data_scaricata"] == "2026-12-10"
    assert c["ultima_asta_valida"] == "2026-10-08"
    assert c["scartate_recenti"] == [{"data": "2026-12-10", "termine": "10-Year", "manca": ["primaryDealerAccepted"]}]
    assert q["fonte_indietro"] is True
    assert "indietro" in at.in_markdown(q)


def test_fonte_aggiornata_non_e_indietro(tmp_path):
    class C:
        cartella_dati = tmp_path
    q = at.raccogli(C, http=lambda url: json.dumps(_storia(_asta("2026-12-16")) if "Note" in url else []).encode(),
                    oggi=date(2026, 12, 18))
    assert q["fonte_indietro"] is False and q["controllo"]["scartate_recenti"] == []


def _td(data, termine="10-Year", originale="10-Year", btc="2.64", alto="4.977", mediana="4.930"):
    """Record del formato TreasuryDirect TA_WS di dicembre 2026 (senza auctionDate, partecipanti per categoria)."""
    return {"securityType": "Note", "securityTerm": termine, "originalSecurityTerm": originale,
            "competitiveAuctionCloseDate": f"{data}T00:00:00", "highYield": alto, "medianYield": mediana,
            "averageYield": "", "bidToCoverRatio": btc, "indirectBiddersCompetitiveParAwarded": "28470252400",
            "indirectBiddersNoncompetitiveParAwarded": "72587500", "primaryDealersCompetitiveParAwarded": "1552000000",
            "primaryDealersNoncompetitiveParAwarded": "0", "totalParAwardedInsideOfOfferingAmount": "39000052500",
            "inflationProtected": "No", "floatingRate": "No", "cusip": "Y"}


def test_formato_treasurydirect_nuovo():
    a = at.leggi([_td("2026-12-08", termine="9-Year 11-Month"), {**_td("2026-12-09"), "inflationProtected": "Yes"}])
    assert len(a) == 1
    a = a[0]
    assert a["termine"] == "10-Year" and a["data"] == "2026-12-08"
    assert a["quota_dealer"] == pytest.approx(1552000000 / 39000052500)
    assert a["quota_indiretti"] == pytest.approx((28470252400 + 72587500) / 39000052500)
    assert a["dispersione_pb"] == pytest.approx(4.7)


def test_raccogli_unisce_treasurydirect_recente_e_storia_di_fiscal_data(tmp_path):
    """TreasuryDirect dà ~60 giorni (fresco), Fiscal Data la storia (fermo al 21/10): servono entrambi."""
    class C:
        cartella_dati = tmp_path
    td = [_td("2026-11-10"), _td("2026-12-08")]
    fd = [r for r in _storia(_asta("2026-10-08")) if r["auctionDate"] < "2026-10-09"] + [_asta("2026-11-10", btc=9.9)]

    def http(url):
        if "Bond" in url:
            return b"[]"
        return json.dumps(td if "treasurydirect" in url else fd).encode()
    q = at.raccogli(C, http=http, oggi=date(2026, 12, 21))
    v = q["scadenze"]["10-Year"]
    assert v["data"] == "2026-12-08" and v["aste_in_storia"] == 11 and v["giudizio"] != "storia corta"
    assert q["controllo"]["fonte_usata"] == "TreasuryDirect + Fiscal Data"
    assert q["fonte_indietro"] is False

    def http_giu(url):
        if "treasurydirect" in url:
            raise OSError("500")
        return json.dumps(_storia(_asta("2026-12-16")) if "Note" in url else []).encode()
    q = at.raccogli(C, http=http_giu, oggi=date(2026, 12, 18))
    assert q["controllo"]["fonte_usata"] == "Fiscal Data" and q["scadenze"]["10-Year"]["data"] == "2026-12-16"
    assert "TreasuryDirect" in q["controllo"]["errori_fonti"]


def test_unisci_preferisce_la_prima_fonte():
    a = at.unisci([at.leggi([_td("2026-11-10")]), at.leggi([_asta("2026-11-10", btc=9.9), _asta("2026-10-10")])])
    assert [x["data"] for x in a] == ["2026-10-10", "2026-11-10"] and a[1]["bid_to_cover"] == pytest.approx(2.64)
