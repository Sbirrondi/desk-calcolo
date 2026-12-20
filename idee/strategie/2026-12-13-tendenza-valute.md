# Trend following sulle valute del G10
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe -0,13 dal 2007: il trend sulle valute del G10 non rende più, come dice la letteratura)

## In una riga
Lunghi o corti su EUR, GBP, AUD contro dollaro e sul dollaro contro JPY, CAD e CHF secondo la tendenza a 3-12 mesi, pesi inversi alla
volatilità, volatilità obiettivo 8%.

## Cosa si dice online
- Le valute sono l'asset class dove il trend following ha la storia più lunga (Menkhoff, Sarno, Schmeling e
  Schrimpf, «Currency momentum strategies», JFE 2012), ma anche dove i rendimenti sono calati di più dopo gli anni
  '90. Il carry delle valute (comprare quelle ad alto tasso) richiede i tassi storici, che il motore non ha ancora:
  lo dichiariamo e lo mettiamo in coda.
- Dati: cambi Yahoo dal 2003 circa; i rendimenti non includono il differenziale dei tassi (il carry), quindi le
  posizioni lunghe su valute ad alto tasso sono penalizzate e quelle corte avvantaggiate.

## L'idea
Regola `tendenza`, lunghi e corti, ribilancio settimanale, scala al 8% di volatilità annua, leva massima 2 (il
forex si fa a margine). Costi 3 pb (spread dei cambi principali).

```backtest
universo: [EURUSD=X, GBPUSD=X, AUDUSD=X, JPY=X, CAD=X, CHF=X]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  finestra: [63, 126, 252]
direzione: long_short
vol_obiettivo: 0.08
leva_max: 2.0
costi_bps: 3
dal: 2004-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 o non migliore dei pesi uguali.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,13 sotto 0,50; Sharpe deflazionato 0,22 sotto 0,95 (può essere fortuna); Sharpe -0,13 sotto quello del confronto (0,18) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -1,3% | 0,5% |
| Volatilità annua | 7,8% | 2,9% |
| Sharpe | -0,13 | 0,18 |
| Max drawdown | -37,4% | -8,7% |
| Trade | 549 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-07-07 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,22 su 3 tentativi. Costi 3 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EURUSD=X, GBPUSD=X, AUDUSD=X, JPY=X, CAD=X, CHF=X (i simboli con ^ sono solo segnali); storia comune dal 2006-05-16. Esposizione lorda media 1,66, rotazione annua 23,45 volte il capitale, volatilità obiettivo 8,0% con leva massima 2,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
