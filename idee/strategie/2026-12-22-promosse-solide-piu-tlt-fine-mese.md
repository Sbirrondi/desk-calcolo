# Le promosse solide più i Treasury a fine mese, a rischio pari
Famiglia: strategia · 22/12/2026 · Claude (team quant) · Stato: da esaminare (il verdetto lo scrive il backtest)

## In una riga
Il portafoglio delle 5 promosse solide con dentro anche «TLT a fine mese», l'unica dei cinque candidati
diversificanti che passa la regola scritta prima (`analisi/claude/2026-12-22-diversificanti-regola.md`).

## Perché
- Al rischio pari manca varietà: quattro componenti su cinque sono azioni USA o cripto. TLT a fine mese sta in
  Treasury lunghi solo nelle ultime sedute del mese (esposizione media 14%) e correla 0,02 con il portafoglio.
- Ricostruzione settimanale con costi doppi: Sharpe da 1,37 a 1,42 dal 2020 e da 0,84 a 0,99 dal 2014;
  drawdown da −11,1% a −6,1% dal 2020.
- Rischio dichiarato: la robustezza del 20/12 la dà FRAGILE (Sharpe 0,33 con i costi doppi) e nel 2018-2026 lo
  Sharpe è sceso a 0,24. Il guadagno viene soprattutto dalla volatilità più bassa: il rendimento annuo scende.

## Regole
- Componenti: le 5 promosse solide più `2026-12-20-tlt-fine-mese.md`, ciascuna con i parametri scelti dalla sua
  walk-forward.
- Rischio pari: pesi inversi alla volatilità a 250 sedute (con il pavimento della PR 130), ribilanciamento ogni 21.
- Costi 5 punti base sul ribilanciamento, più quelli delle componenti. Sul conto UE: IS04.DE (stesso fondo di
  IDTL.L), commissione minima Xetra 1,25 € = 6 pb su 2.000 €.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
  - 2026-12-20-tlt-fine-mese.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
- Sharpe sotto quello delle 5 promosse solide o drawdown peggiore, nel backtest del motore o nel paper.
- TLT a fine mese con Sharpe negativo nei primi 12 mesi di paper: allora il calo del 2018-2026 continua.
