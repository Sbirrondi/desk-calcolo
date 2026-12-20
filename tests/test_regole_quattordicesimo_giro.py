"""Quattordicesimo giro del team quant: carry con il freno del VIX e deriva con la doppia sorpresa."""

import pandas as pd

from desk import portafogli as pf


def _carry(vix):
    idx = pd.bdate_range("2020-01-01", periods=len(vix))
    c = pd.DataFrame({"ALTO": 1.0, "BASSO": 1.0, "fred:A": 5.0, "fred:B": 0.0, "fred:USD": 2.0, "^VIX": vix},
                     index=idx)
    c.attrs["tassi"] = {"ALTO": ["fred:A", "fred:USD"], "BASSO": ["fred:B", "fred:USD"]}
    return c


def test_carry_si_spegne_quando_il_vix_supera_la_soglia_anche_tra_due_ribilanci():
    vix = [15.0] * 30 + [35.0] * 5 + [15.0] * 30
    c = _carry(vix)
    w = pf.carry(c, primi=1, ribilancio=21, vix_max=25)
    assert w["ALTO"].iloc[10] == 1 and w["BASSO"].iloc[10] == -1
    assert (w.iloc[30:35][["ALTO", "BASSO"]] == 0).all().all()  # stress: fuori subito, non al ribilancio
    assert w["ALTO"].iloc[40] == 1  # il VIX è tornato sotto: si rientra
    assert w["^VIX"].abs().max() == 0


def test_carry_senza_freno_ignora_il_vix():
    c = _carry([15.0] * 30 + [35.0] * 5)
    w = pf.carry(c, primi=1, ribilancio=1)
    assert (w["ALTO"] == 1).all()


def test_deriva_doppia_sorpresa_chiede_entrambe_le_sorprese():
    idx = pd.bdate_range("2020-01-01", periods=10)
    c = pd.DataFrame({"X": 1.0, "Y": 1.0, "Z": 1.0,
                      "sue:X": 2.0, "ear:X": 1.5,   # entrambe forti: compra
                      "sue:Y": 3.0, "ear:Y": 0.1,   # solo i conti, il prezzo non conferma
                      "sue:Z": -2.0, "ear:Z": -1.0},  # entrambe negative: corto
                     index=idx)
    w = pf.deriva_utili(c, primi=1, ribilancio=1, soglia=0.5, fonte="sue+ear")
    assert (w["X"] == 1).all() and (w["Y"] == 0).all() and (w["Z"] == -1).all()
    w2 = pf.deriva_utili(c, primi=2, ribilancio=1, soglia=0.5, fonte="sue+ear")
    assert (w2["X"] == 0.5).all() and (w2["Y"] == 0).all()  # la quota del titolo non confermato resta in liquidità


def test_scarica_riprova_sui_403_e_si_arrende_dopo_i_tentativi():
    from urllib.error import HTTPError

    import pytest

    from desk import fonti_quant as fq

    chiamate, attese = [], []

    def fallisce_due_volte():
        chiamate.append(1)
        if len(chiamate) < 3:
            raise HTTPError("u", 403, "Forbidden", None, None)
        return b"ok"

    assert fq.con_tentativi(fallisce_due_volte, attese=(1, 2, 3), dormi=attese.append) == b"ok"
    assert attese == [1, 2]

    def sempre_404():
        raise HTTPError("u", 404, "Not Found", None, None)

    with pytest.raises(HTTPError):
        fq.con_tentativi(sempre_404, attese=(1,), dormi=attese.append)
    assert attese == [1, 2]  # un 404 non si riprova


def test_errore_http_dice_quale_indirizzo(monkeypatch, capsys):
    from urllib.error import HTTPError

    from desk import cli

    def esplode(args, config):
        raise HTTPError("https://esempio.org/dati.csv", 403, "Forbidden", None, None)

    monkeypatch.setattr(cli, "carica_config", lambda: None)
    parser = cli.costruisci_parser()
    args = parser.parse_args(["tesi", "valida"])
    args.func = esplode
    monkeypatch.setattr(cli, "costruisci_parser", lambda: type("P", (), {"parse_args": lambda self, a: args})())
    assert cli.main([]) == 1
    assert "https://esempio.org/dati.csv" in capsys.readouterr().err


def test_fred_usa_la_copia_quando_rifiuta(tmp_path):
    from urllib.error import HTTPError

    import pytest

    from desk import fonti_quant as fq

    testo = "observation_date,DTB3\n2024-01-02,5.2\n"
    assert fq.csv_fred("DTB3", scarica=lambda: testo, cartella=tmp_path) == testo
    assert (tmp_path / "DTB3.csv").read_text() == testo  # copia salvata

    def rifiuta():
        raise HTTPError("u", 403, "Forbidden", None, None)

    assert fq.csv_fred("DTB3", scarica=rifiuta, cartella=tmp_path) == testo
    with pytest.raises(HTTPError):  # senza copia l'errore resta
        fq.csv_fred("NFCI", scarica=rifiuta, cartella=tmp_path)


def test_dtb3_dal_tesoro_quando_fred_rifiuta(tmp_path, monkeypatch):
    from datetime import date
    from urllib.error import HTTPError

    from desk import fonti_quant as fq

    def http(url):
        anno = int(url.split("daily-treasury-rates.csv/")[1][:4])
        return f"Date,1 Mo,3 Mo,6 Mo\n01/02/{anno},5.0,{anno - 2000}.5,5.1\n"

    testo = fq.csv_da_tesoro("DTB3", http=http, oggi=date(1991, 6, 1))
    assert testo == "observation_date,DTB3\n1990-01-02,-10.5\n1991-01-02,-9.5\n"
    assert fq.serie_fred_da_csv(testo, 2, fino=date(1991, 1, 10)).iloc[-1] == -9.5

    def rifiuta():
        raise HTTPError("u", 403, "Forbidden", None, None)

    monkeypatch.setitem(fq.RICAMBI_TESORO, "DTB3", ("daily_treasury_yield_curve", "3 mo", date.today().year))
    monkeypatch.setattr(fq, "_scarica", lambda u, sec=False: http(u).encode())
    assert fq.csv_fred("DTB3", scarica=rifiuta, cartella=tmp_path).startswith("observation_date,DTB3\n")


def test_tentativi_smettono_di_aspettare_su_un_sito_bloccato():
    from urllib.error import HTTPError

    from desk import fonti_quant as fq

    fq._FALLITI.clear()
    attese = []

    def rotto():
        raise HTTPError("u", 403, "Forbidden", None, None)

    for _ in range(3):
        try:
            fq.con_tentativi(rotto, attese=(1, 2), dormi=attese.append, sito="fred.example")
        except HTTPError:
            pass
    assert attese == [1, 2, 1, 2]  # i primi due indirizzi aspettano, il terzo no
    assert fq.con_tentativi(lambda: b"ok", attese=(1,), dormi=attese.append, sito="fred.example") == b"ok"
    assert fq._FALLITI["fred.example"] == 0
    fq._FALLITI.clear()
