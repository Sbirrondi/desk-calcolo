"""Regole fiscali italiane per un residente con un conto titoli estero (IBKR), verificate il 22/12/2026.

Ogni regola ha la sua fonte; i punti incerti sono segnati «da confermare» e vanno chiesti a un commercialista. I
numeri del desk (piano paper, contributo al nucleo, pagina di decisione) usano queste costanti.

Fonti:
- Aliquota 26% dal 1/7/2014 e 12,5% sui titoli pubblici italiani e di Stati della white list: art. 3 D.L. 66/2014,
  Agenzia delle Entrate, circolare 19/E del 27/6/2014, par. 1-2.
- Fondi ed ETF armonizzati: i proventi da cessione o rimborso delle quote sono redditi di capitale (art. 44, c. 1,
  lett. g, TUIR); la quota riferibile ai titoli pubblici si tassa con la base ridotta al 48,08% (12,5/26), in
  proporzione alla percentuale media dell'attivo investito in titoli pubblici negli ultimi due prospetti
  (semestrali o annuali) redatti entro il semestre solare precedente: D.M. 13/12/2011, art. 1; circ. 19/E, par. 5.1.
- Le minusvalenze su quote di fondi ed ETF sono redditi diversi (art. 67, c. 1, lett. c-ter, TUIR): compensano solo
  plusvalenze che sono redditi diversi (azioni singole, ETC, certificati, derivati), non i guadagni di altri ETF;
  la quota riferibile ai titoli pubblici conta per il 48,08% (circ. 19/E, par. 5.1).
- Le minusvalenze eccedenti si riportano fino al quarto periodo d'imposta successivo (art. 68, c. 5, TUIR).
- IVAFE: 0,2% l'anno sul valore di mercato al 31/12 dei prodotti finanziari detenuti all'estero, in proporzione ai
  giorni di possesso (0,4% per quelli in Stati a fiscalità privilegiata); conti correnti esteri 34,20 € l'anno,
  non dovuti se la giacenza media annua non supera 5.000 €. Si paga con F24 nei termini dell'IRPEF (art. 19,
  c. 18-20, D.L. 201/2011; quadro RW).
- Con un intermediario estero che non fa da sostituto d'imposta vale il regime dichiarativo: redditi di capitale
  esteri nel quadro RM, plusvalenze e minusvalenze (redditi diversi) nel quadro RT, attività estere e IVAFE nel
  quadro RW, ogni anno nel modello Redditi.
"""

from __future__ import annotations

from datetime import date

ALIQUOTA = 0.26
ALIQUOTA_TITOLI_STATO = 0.125
QUOTA_IMPONIBILE_TITOLI_STATO = round(ALIQUOTA_TITOLI_STATO / ALIQUOTA, 4)  # 0,4808
ANNI_RIPORTO_MINUS = 4
IVAFE_TITOLI = 0.002
IVAFE_CONTO_CORRENTE_EUR = 34.20
SOGLIA_GIACENZA_CONTO_EUR = 5000.0


def aliquota_fondo(quota_titoli_stato: float) -> float:
    """Aliquota effettiva sul guadagno di un fondo o ETF armonizzato che investe la quota data in titoli pubblici
    italiani o della white list (Treasury USA compresi). Con quota 1 è il 12,5%, con quota 0 il 26%."""
    q = min(max(float(quota_titoli_stato), 0.0), 1.0)
    return ALIQUOTA * (1 - q + q * QUOTA_IMPONIBILE_TITOLI_STATO)


def minus_deducibile(perdita: float, quota_titoli_stato: float = 0.0) -> float:
    """Parte di una minusvalenza su un fondo o ETF che si può dedurre dai redditi diversi."""
    q = min(max(float(quota_titoli_stato), 0.0), 1.0)
    return abs(perdita) * (1 - q + q * QUOTA_IMPONIBILE_TITOLI_STATO)


def scadenza_minus(anno_realizzo: int) -> int:
    """Ultimo anno in cui una minusvalenza realizzata nell'anno dato si può ancora usare."""
    return int(anno_realizzo) + ANNI_RIPORTO_MINUS


def imposta_anno(operazioni: list[dict], minus_pregresse: list[dict] | None = None,
                 anno: int | None = None) -> dict:
    """Imposta di un anno su operazioni chiuse. Ogni operazione: {"tipo": "etf" | "diverso", "risultato": euro,
    "quota_titoli_stato": 0-1}. I guadagni degli ETF (redditi di capitale) si tassano uno per uno, senza compensare
    nulla; le perdite degli ETF e i risultati dei redditi diversi vanno nel cesto dei redditi diversi, che usa anche
    le minus pregresse non scadute ({"anno": a, "importo": euro}). Restituisce imposta e minus da riportare."""
    anno = anno or date.today().year
    imposta, guadagni_diversi, minus_anno = 0.0, 0.0, 0.0
    for o in operazioni:
        r, q = float(o["risultato"]), float(o.get("quota_titoli_stato") or 0.0)
        if o["tipo"] == "etf":
            if r > 0:
                imposta += r * aliquota_fondo(q)
            else:
                minus_anno += minus_deducibile(r, q)
        elif r > 0:
            guadagni_diversi += r
        else:
            minus_anno += -r
    disponibili = sorted(({"anno": int(m["anno"]), "importo": float(m["importo"])} for m in (minus_pregresse or [])
                          if scadenza_minus(int(m["anno"])) >= anno), key=lambda m: m["anno"])
    netto = guadagni_diversi - minus_anno
    riporto = []
    if netto < 0:
        riporto.append({"anno": anno, "importo": -netto})
        netto = 0.0
    for m in disponibili:  # le più vecchie prima, perché scadono prima
        usa = min(m["importo"], netto)
        netto -= usa
        if m["importo"] - usa > 0:
            riporto.append({"anno": m["anno"], "importo": m["importo"] - usa})
    imposta += netto * ALIQUOTA
    return {"imposta": round(imposta, 2), "minus_da_riportare": sorted(riporto, key=lambda m: m["anno"])}


def ivafe(valore_31_12: float, giorni: int = 365, giacenza_media_conto: float = 0.0,
          paradiso_fiscale: bool = False) -> float:
    """IVAFE di un anno: 0,2% del valore dei titoli al 31/12 per i giorni di possesso, più 34,20 € per il conto
    corrente se la giacenza media supera 5.000 €."""
    aliq = 2 * IVAFE_TITOLI if paradiso_fiscale else IVAFE_TITOLI
    titoli = float(valore_31_12) * aliq * min(int(giorni), 365) / 365
    conto = IVAFE_CONTO_CORRENTE_EUR if giacenza_media_conto > SOGLIA_GIACENZA_CONTO_EUR else 0.0
    return round(titoli + conto, 2)


def adempimenti(intermediario_estero: bool = True) -> list[str]:
    """Cosa va in dichiarazione con un conto titoli estero senza sostituto d'imposta."""
    if not intermediario_estero:
        return []  # regime amministrato: le imposte le versa l'intermediario italiano
    return ["quadro RW: valore dei titoli e del conto, IVAFE",
            "quadro RM: proventi e guadagni di fondi ed ETF (redditi di capitale)",
            "quadro RT: plusvalenze e minusvalenze (redditi diversi), anche quelle da riportare",
            "F24: saldo e acconti di imposte sostitutive e IVAFE nei termini dell'IRPEF"]
