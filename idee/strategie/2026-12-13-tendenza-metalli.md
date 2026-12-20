# Tendenza sui metalli (oro, argento, rame, platino, palladio)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,05 contro 0,40)

## In una riga
Lungo i metalli sopra la loro media di lungo periodo, corto quelli sotto, pesi a volatilità inversa.

## Cosa si dice online
Il trend following sulle materie prime è tra i più documentati (Hurst, Ooi e Pedersen, «A Century of Evidence on
Trend-Following Investing», 2017); i metalli sono tra i mercati dove funziona meglio. La rottura sull'oro da sola era
stata bocciata (GLD): qui c'è un paniere.

## L'idea
ETF fisici o su future (GLD, SLV, CPER, PPLT, PALL; dal 2011), regola `tendenza` con media mobile, lungo e corto,
ribilancio settimanale, costi 10 pb. Lo short di ETF su metalli richiede il prestito titoli (IBKR lo offre su questi).

```backtest
universo: [GLD, SLV, CPER, PPLT, PALL]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  media: [100, 200]
direzione: long_short
costi_bps: 10
```

## Cosa la smentirebbe
Sharpe sotto 0,5 o non vicino ai metalli a pesi uguali.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,05 sotto 0,50; Sharpe deflazionato 0,47 sotto 0,95 (può essere fortuna); Sharpe 0,05 sotto quello del confronto (0,40) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -0,6% | 6,7% |
| Volatilità annua | 17,2% | 22,4% |
| Sharpe | 0,05 | 0,40 |
| Max drawdown | -54,9% | -46,5% |
| Trade | 307 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2014-11-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,47 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo GLD, SLV, CPER, PPLT, PALL (i simboli con ^ sono solo segnali); storia comune dal 2011-11-15. Esposizione lorda media 1,00, rotazione annua 11,67 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
