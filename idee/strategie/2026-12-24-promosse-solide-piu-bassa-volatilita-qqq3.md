# Le promosse solide più la bassa volatilità, a rischio pari, versione comprabile da un conto UE (QQQ3 al posto di TQQQ)
Famiglia: strategia · 24/12/2026 · Claude (team strategie algo) · Stato: da rivedere (versione comprabile da un conto UE di 2026-12-20-promosse-solide-piu-bassa-volatilita; in gara dal 24/12, accanto all'originale)

## In una riga
La stessa combinata di `2026-12-20-promosse-solide-piu-bassa-volatilita`, con la componente Nasdaq a leva eseguita su QQQ3 (ETN con KID, Londra) invece
che su TQQQ, che un conto UE non può comprare. Le altre componenti restano quelle dell'originale (in paper sugli
ETF USA, che hanno equivalenti UCITS misurati in `desk/ucits.py`). Misura dell'equivalente in
analisi/claude/2026-12-24-equivalenti-ue-verdetto.md.

## L'idea
```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-24-filtro-200-giorni-nasdaq-leva-qqq3.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
  - 2026-12-20-settori-bassa-volatilita.md
  - 2026-12-20-settori-europa-bassa-volatilita.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Le stesse soglie dell'originale; in più, scarto della componente QQQ3 dal TQQQ oltre 6 punti l'anno.
