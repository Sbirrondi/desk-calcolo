# Carry sulle valute emergenti (tassi FRED)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,02, drawdown -45% con la lira turca)

## In una riga
Lunghi sulle 2 valute emergenti con il tasso più alto e corti sulle 2 con il più basso, contro dollaro (peso
messicano, rand, zloty, fiorino, corona ceca, won, lira turca), incassando il differenziale.

## Cosa si dice online
- Sulle valute emergenti il carry è rimasto più alto che sul G10 dopo il 2008 (Bank for International Settlements,
  rapporti 2019-2024; Della Corte, Riddiough e Sarno 2016), con crolli più profondi: 2008, 2013 (taper tantrum),
  2018 (Turchia), 2020.
- La lira turca ha tasso altissimo e svalutazione continua: è il test di stress della regola.
- Dati: tassi a 3 mesi dell'OCSE da FRED con 45 giorni di ritardo; cambi Yahoo quotati come valuta per dollaro, quindi
  la gamba lunga incassa il tasso USA meno quello locale (il segno lo gestisce il campo `tassi:`).

## L'idea
Ribilancio mensile, volatilità obiettivo 8%, leva massima 2, costi 10 pb (spread dei cambi emergenti).

```backtest
universo: [MXN=X, ZAR=X, PLN=X, HUF=X, CZK=X, KRW=X, TRY=X, "fred:IR3TIB01MXM156N", "fred:IR3TIB01ZAM156N", "fred:IR3TIB01PLM156N", "fred:IR3TIB01HUM156N", "fred:IR3TIB01CZM156N", "fred:IR3TIB01KRM156N", "fred:IR3TIB01TRM156N", "fred:IR3TIB01USM156N"]
tassi:
  MXN=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01MXM156N"]
  ZAR=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01ZAM156N"]
  PLN=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01PLM156N"]
  HUF=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01HUM156N"]
  CZK=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01CZM156N"]
  KRW=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01KRM156N"]
  TRY=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01TRM156N"]
regola: carry
parametri: {ribilancio: 21}
prove:
  primi: [1, 2]
direzione: long_short
vol_obiettivo: 0.08
leva_max: 2.0
costi_bps: 10
dal: 2004-01-01
```

## Cosa la smentirebbe
Sharpe sotto 0,5 o drawdown peggiore del paniere a pesi uguali (che incassa anch'esso il carry).

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · solo 18 trade fuori campione (minimo 30); Sharpe fuori campione 0,02 sotto 0,50; Sharpe deflazionato 0,47 sotto 0,95 (può essere fortuna); Sharpe 0,02 sotto quello del confronto (0,12) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -0,2% | 0,7% |
| Volatilità annua | 8,7% | 8,8% |
| Sharpe | 0,02 | 0,12 |
| Max drawdown | -45,0% | -23,0% |
| Trade | 18 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2009-06-05 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,47 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 22,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo MXN=X, ZAR=X, PLN=X, HUF=X, CZK=X, KRW=X, TRY=X, fred:IR3TIB01MXM156N, fred:IR3TIB01ZAM156N, fred:IR3TIB01PLM156N, fred:IR3TIB01HUM156N, fred:IR3TIB01CZM156N, fred:IR3TIB01KRM156N, fred:IR3TIB01TRM156N, fred:IR3TIB01USM156N (i simboli con ^ sono solo segnali); storia comune dal 2005-01-03. Esposizione lorda media 1,35, rotazione annua 5,56 volte il capitale, volatilità obiettivo 8,0% con leva massima 2,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
