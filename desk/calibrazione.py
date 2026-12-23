"""B-081. Calibrazione delle probabilità: Brier e affidabilità per metodo e per autore, sulle tesi già giudicate.

Metodi: `analista` (la probabilità dichiarata nella tesi), `codice` (`desk livelli` a volatilità costante con i gap,
B-041b) e `gjr` (GJR-GARCH, B-058). Le probabilità del codice misurano «obiettivo prima dello stop»: con la regola
dello stop (PM 20/12) l'evento è vicino a quello della pagella ma non identico; il confronto è indicativo finché il
campione non è grande.
"""

from statistics import mean

METODI = {"analista": "probabilita", "codice": "probabilita_codice", "gjr": "probabilita_gjr",
          "caso": "probabilita_caso"}  # caso: passeggiata casuale senza deriva, il confronto «resta tutto com'è»
FASCE = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
MINIMO = 20


def _misura(coppie: list[tuple[float, int]]) -> dict:
    fasce = []
    for da, a in zip(FASCE, FASCE[1:]):
        dentro = [(p, e) for p, e in coppie if da <= p < a or (a == 1.0 and p == 1.0)]
        fasce.append({"da": da, "a": a, "n": len(dentro),
                      "prevista": mean(p for p, _ in dentro) if dentro else None,
                      "osservata": mean(e for _, e in dentro) if dentro else None})
    return {"n": len(coppie), "brier": mean((p - e) ** 2 for p, e in coppie) if coppie else None,
            "frequenza": mean(e for _, e in coppie) if coppie else None, "fasce": fasce}


def calibra(righe: list[dict]) -> dict:
    metodi = {nome: _misura([(r[campo], r["esito"]) for r in righe if r.get(campo) is not None])
              for nome, campo in METODI.items()}
    autori = {}
    for autore in sorted({r.get("autore") or "n.d." for r in righe}):
        autori[autore] = _misura([(r["probabilita"], r["esito"]) for r in righe
                                  if (r.get("autore") or "n.d.") == autore and r.get("probabilita") is not None])
    return {"metodi": metodi, "autori": autori}


def metodo_migliore(righe: list[dict], minimo: int = MINIMO) -> str | None:
    """Il metodo con il Brier più basso sulle stesse tesi; None se il campione comune è sotto `minimo`."""
    candidati = {}
    for nome, campo in METODI.items():
        comuni = [r for r in righe if r.get(campo) is not None and r.get("probabilita") is not None]
        if len(comuni) >= minimo:
            candidati[nome] = mean((r[campo] - r["esito"]) ** 2 for r in comuni)
    return min(candidati, key=candidati.get) if candidati else None


def _n(x, formato=".2f"):
    return "–" if x is None else format(x, formato).replace(".", ",")


def in_markdown(c: dict, minimo: int = MINIMO) -> str:
    righe = ["## Calibrazione delle probabilità (B-081)", ""]
    if not any(m["n"] for m in c["metodi"].values()):
        return "\n".join(righe + ["Nessuna previsione giudicata: la calibrazione parte con le prime tesi chiuse.", ""])
    righe += ["Brier: più basso è meglio (0,25 = dire sempre 50%). Affidabilità: se la frequenza osservata in una "
              "fascia è lontana dalla probabilità media prevista, il metodo è troppo sicuro o troppo prudente.", "",
              "| Metodo | Tesi | Brier | p 0-0,2 | 0,2-0,4 | 0,4-0,6 | 0,6-0,8 | 0,8-1 |",
              "|---|---:|---:|---|---|---|---|---|"]

    def celle(m):
        return " | ".join("–" if not f["n"] else f"{_n(f['prevista'])} → {_n(f['osservata'])} ({f['n']})"
                          for f in m["fasce"])

    for nome, m in c["metodi"].items():
        if m["n"]:
            righe.append(f"| {nome} | {m['n']} | {_n(m['brier'], '.3f')} | {celle(m)} |")
    righe += ["", "| Autore | Tesi | Brier | p 0-0,2 | 0,2-0,4 | 0,4-0,6 | 0,6-0,8 | 0,8-1 |",
              "|---|---:|---:|---|---|---|---|---|"]
    for nome, m in c["autori"].items():
        if m["n"]:
            righe.append(f"| {nome} | {m['n']} | {_n(m['brier'], '.3f')} | {celle(m)} |")
    righe += ["", f"Ogni cella: probabilità media prevista → frequenza osservata (tesi). Il metodo migliore decide "
              f"quale probabilità manda una nota al critico solo da {minimo} tesi in comune.", ""]
    return "\n".join(righe)
