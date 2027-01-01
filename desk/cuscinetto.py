"""B-180. Quando i Treasury fanno da cuscinetto al Nasdaq, in dollari e in euro.

Nata dalla fucina del 21/12 (`idee/macro/2026-12-21-cuscinetto-dei-treasury.md`). Gira nel mattino pubblico su QQQ,
IEF (7-10 anni), TLT (20+ anni) ed euro/dollaro, con tutta la storia di Yahoo e chiusure rettificate per le cedole.

- Rendimenti settimanali (venerdì su venerdì, solo settimane chiuse); correlazione a 13 e 52 settimane.
- **Regime** dalla correlazione a 13 settimane QQQ-IEF in dollari: «protegge» sotto −0,2, «non protegge» sopra +0,2;
  in mezzo resta quello di prima, per non cambiare idea a ogni oscillazione intorno allo zero.
- **Serve a qualcosa?** Nelle settimane in cui QQQ perde almeno il 3%, quanto hanno reso i bond a seconda del regime
  noto la settimana prima. Senza questo passo il semaforo descriverebbe il passato e basta.
- Riga per il brief solo quando il regime cambia, il lunedì e il martedì dopo.

Fonte: Yahoo Finance via yfinance, gratuita. La rete sta solo in `scarica`.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Callable

import pandas as pd

AZIONI, BOND, CAMBIO = "QQQ", ("IEF", "TLT"), "EURUSD=X"
SOGLIA, CALO = 0.2, -0.03
CORTA, LUNGA = 13, 52


def settimane(serie: dict[str, pd.Series], oggi: date) -> pd.DataFrame:
    """Rendimenti settimanali in dollari (colonna `X`) e in euro (`X_eur`), solo settimane già chiuse."""
    ven = pd.DataFrame({n: serie[n].resample("W-FRI").last() for n in (AZIONI, *BOND, CAMBIO)})
    rend = ven[ven.index < pd.Timestamp(oggi)].pct_change(fill_method=None).dropna(subset=[AZIONI, *BOND])
    for n in (AZIONI, *BOND):  # EURUSD = dollari per un euro: se scende, il titolo in dollari vale di più in euro
        rend[f"{n}_eur"] = (1 + rend[n]) / (1 + rend[CAMBIO]) - 1
    return rend


def stato(corr: pd.Series, soglia: float = SOGLIA) -> pd.Series:
    out, ora = [], None
    for c in corr:
        if c <= -soglia:
            ora = "protegge"
        elif c >= soglia:
            ora = "non protegge"
        out.append(ora)
    return pd.Series(out, index=corr.index, dtype=object)


def regimi(s: pd.DataFrame, bond: str) -> pd.DataFrame:
    out = pd.DataFrame({f"corr_{n}{suff}": s[AZIONI + suff].rolling(n).corr(s[bond + suff])
                        for n in (CORTA, LUNGA) for suff in ("", "_eur")})
    out["regime"] = stato(out[f"corr_{CORTA}"])
    return out


def episodi(regime: pd.Series) -> list[dict]:
    r = regime.dropna()
    gruppi = (r != r.shift()).cumsum()
    return [{"regime": g.iloc[0], "dal": g.index[0].date().isoformat(), "al": g.index[-1].date().isoformat(),
             "settimane": len(g)} for _, g in r.groupby(gruppi)]


def cali(s: pd.DataFrame, regime: pd.Series, colonna: str, soglia: float = CALO) -> dict[str, dict]:
    """Resa del bond nelle settimane di calo di QQQ, secondo il regime noto alla fine della settimana prima."""
    prima, giu = regime.shift(1), s[AZIONI] <= soglia
    out = {}
    for nome in ("protegge", "non protegge"):
        x = s.loc[giu & (prima == nome), colonna].dropna()
        out[nome] = {"n": len(x), "media_pct": round(100 * float(x.mean()), 2) if len(x) else None,
                     "positivi_pct": round(100 * float((x > 0).mean())) if len(x) else None}
    return out


def scarica() -> dict[str, pd.Series]:  # pragma: no cover - rete
    import yfinance as yf

    from .backtest import cambio_yahoo

    out = {}
    for n in (AZIONI, *BOND, CAMBIO):
        c = cambio_yahoo(n, yf.Ticker(n).history(period="max", auto_adjust=True))["Close"].dropna()
        if c.empty:
            raise ValueError(f"nessuna chiusura per {n}")
        c.index = pd.to_datetime([g.date() for g in c.index])
        out[n] = c[~c.index.duplicated(keep="last")]
    return out


def _n(v) -> float | None:
    return None if v is None or pd.isna(v) else round(float(v), 2)


def raccogli(config, oggi: date | None = None, scarica: Callable[[], dict] = scarica) -> dict:
    oggi = oggi or date.today()
    s = settimane(scarica(), oggi)
    r = regimi(s, "IEF")
    ep = episodi(r["regime"])
    if not ep:
        raise ValueError(f"storia troppo corta: {len(s)} settimane")
    ora, durate = ep[-1], {}
    for nome in ("protegge", "non protegge"):
        d = [e["settimane"] for e in ep[:-1] if e["regime"] == nome]
        durate[nome] = {"episodi": len(d), "mediana": float(pd.Series(d).median()) if d else None}
    corr = {b: {k: _n(v) for k, v in regimi(s, b).drop(columns="regime").iloc[-1].items()} for b in BOND}
    esito = {"data": oggi.isoformat(), "creato": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
             "fonte": "Yahoo Finance, chiusure rettificate", "dal": s.index[0].date().isoformat(),
             "settimana": s.index[-1].date().isoformat(), "settimane": len(s), "regime": ora["regime"],
             "regime_dal": ora["dal"], "regime_settimane": ora["settimane"], "correlazioni": corr, "durate": durate,
             "quota_protegge_pct": round(100 * float((r["regime"].dropna() == "protegge").mean())),
             "cali": {c: cali(s, r["regime"], c) for b in BOND for c in (b, f"{b}_eur")}, "episodi": ep[-8:],
             "righe_brief": []}
    recente = (oggi - s.index[-1].date()).days <= 4  # lunedì e martedì: poi il brief non lo ripete
    if len(ep) > 1 and ora["settimane"] == 1 and recente:
        c = corr["IEF"][f"corr_{CORTA}"]
        esito["righe_brief"] = [
            f"Treasury e Nasdaq: da questa settimana i bond «{ora['regime']}» "
            f"(correlazione a {CORTA} settimane {c:+.2f}; prima «{ep[-2]['regime']}» per {ep[-2]['settimane']} settimane)."]
    d = config.cartella_dati / "cuscinetto"
    d.mkdir(parents=True, exist_ok=True)
    (d / "ultimo.json").write_text(json.dumps(esito, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "ultimo.md").write_text(in_markdown(esito), encoding="utf-8")
    return esito


def in_markdown(e: dict) -> str:
    def f(v, segno="+.2f"):
        return "–" if v is None else format(v, segno)

    out = [f"# Cuscinetto dei Treasury · {e['data']}", "",
           f"Regime: i bond **{'proteggono' if e['regime'] == 'protegge' else 'non proteggono'}** il Nasdaq dalla "
           f"settimana del {e['regime_dal']} ({e['regime_settimane']} settimane). Dati fino al {e['settimana']}.", ""]
    if e["righe_brief"]:
        out += ["## Per il brief", ""] + [f"- {x}" for x in e["righe_brief"]] + [""]
    out += ["## Correlazione con QQQ", "", "| Bond | 13 settimane | 52 settimane | 13 in euro | 52 in euro |",
            "|---|---:|---:|---:|---:|"]
    for b, c in e["correlazioni"].items():
        out.append(f"| {b} | {f(c['corr_13'])} | {f(c['corr_52'])} | {f(c['corr_13_eur'])} | {f(c['corr_52_eur'])} |")
    out += ["", f"## Storia dal {e['dal']} ({e['settimane']} settimane)", "",
            f"- I bond proteggevano nel {e['quota_protegge_pct']}% delle settimane."]
    for nome, d in e["durate"].items():
        out.append(f"- Regime «{nome}»: {d['episodi']} episodi chiusi, durata mediana "
                   f"{'–' if d['mediana'] is None else format(d['mediana'], '.0f')} settimane.")
    out += ["", f"## Settimane con QQQ a {100 * CALO:.0f}% o peggio, secondo il regime noto la settimana prima", "",
            "| Bond | Proteggeva: n | Resa media | In rialzo | Non proteggeva: n | Resa media | In rialzo |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c, v in e["cali"].items():
        celle = [f"{v[k]['n']} | {f(v[k]['media_pct'])}% | {f(v[k]['positivi_pct'], '.0f')}%"
                 for k in ("protegge", "non protegge")]
        out.append(f"| {c.replace('_eur', ' in euro')} | {' | '.join(celle)} |")
    out += ["", f"Fonte: {e['fonte']}. Le colonne in euro partono da quando Yahoo ha il cambio (fine 2003). Correlazioni "
            "su 13 settimane sono rumorose: il regime cambia solo oltre ±0,2. Non è un segnale di trading."]
    return "\n".join(out) + "\n"
