"""Non-regressione (caso PR 110): ogni parametro fissato nel registro del paper trading deve essere ancora accettato
dalla regola della sua strategia. Se rinomini un parametro, aggiungi la traduzione in
`backtest.normalizza_parametri` invece di cambiare il registro."""

import inspect
import json
from pathlib import Path

import pytest

from desk import backtest as bt
from desk import combinata as cb
from desk import portafogli as pf

RADICE = Path(__file__).resolve().parents[1]
REGISTRO = RADICE / "dati" / "paper" / "registro.json"


def _voci():
    if not REGISTRO.is_file():
        return []
    return [(k, v) for k, v in json.loads(REGISTRO.read_text(encoding="utf-8")).items() if v.get("parametri")]


def _controlla(s, parametri: dict, nome: str) -> None:
    if hasattr(s, "componenti"):
        for comp, par in parametri["componenti"].items():
            figlia = bt.leggi_strategia(cb.risolvi(RADICE / "idee" / "strategie", comp).read_text(encoding="utf-8"))
            _controlla(figlia, par, f"{nome} → {comp}")
        return
    if isinstance(s, pf.StrategiaMulti):
        regola, p = pf.REGOLE_MULTI[s.regola], parametri
    else:
        regola, p = bt.REGOLE[s.regola], bt.normalizza_parametri(s.regola, parametri)
    try:
        inspect.signature(regola).bind(None, **p)
    except TypeError as e:
        pytest.fail(f"{nome}: i parametri fissati {parametri} non vanno più bene per la regola {s.regola} ({e})")


@pytest.mark.parametrize("nome,voce", _voci(), ids=[k for k, _ in _voci()])
def test_parametri_del_registro_accettati(nome, voce):
    f = RADICE / voce["file"]
    if not f.is_file():
        pytest.skip(f"{voce['file']} non c'è più")
    _controlla(bt.leggi_strategia(f.read_text(encoding="utf-8")), voce["parametri"], nome)


def test_il_controllo_trova_una_rinomina_rotta():
    s = bt.Strategia("X", "sopra_media")
    with pytest.raises(pytest.fail.Exception):
        _controlla(s, {"lunghezza": 200}, "prova")
    _controlla(s, {"veloce": 1, "lenta": 200}, "prova")  # tradotta
