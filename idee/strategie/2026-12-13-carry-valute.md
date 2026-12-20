# Carry delle valute del G10 (tassi FRED)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,16 dal 2010, blocco 2014-2018 negativo: il carry del G10 non rende più dopo il 2008)

## In una riga
Lunghi sulle 2 valute con il tasso a 3 mesi più alto, corti sulle 2 con il più basso, contro dollaro, incassando il
differenziale di tasso giorno per giorno.

## Cosa si dice online
- Il carry delle valute è uno dei premi più documentati (Lustig e Verdelhan 2007; Koijen, Moskowitz, Pedersen e Vrugt,
  «Carry», JFE 2018), con crolli rari ma violenti (2008, il franco svizzero nel 2015): «salire con le scale, scendere
  con l'ascensore».
- Il trend sulle stesse valute è stato scartato dal desk il 13/12 (Sharpe -0,13), ma senza il differenziale di tasso;
  qui il differenziale c'è.
- Dati: tassi interbancari a 3 mesi dell'OCSE da FRED, mensili, usati con 45 giorni di ritardo (prudente).

## L'idea
Universo: EUR, GBP, AUD, JPY, CAD, CHF contro dollaro. I cambi «USD per valuta» (EURUSD=X) incassano tasso estero
meno tasso USA; quelli «valuta per USD» (JPY=X) il contrario. Ribilancio mensile, volatilità obiettivo 8%, leva
massima 2 (forex a margine), costi 3 pb.

```backtest
universo: [EURUSD=X, GBPUSD=X, AUDUSD=X, JPY=X, CAD=X, CHF=X, "fred:IR3TIB01EZM156N", "fred:IR3TIB01GBM156N", "fred:IR3TIB01AUM156N", "fred:IR3TIB01JPM156N", "fred:IR3TIB01CAM156N", "fred:IR3TIB01CHM156N", "fred:IR3TIB01USM156N"]
tassi:
  EURUSD=X: ["fred:IR3TIB01EZM156N", "fred:IR3TIB01USM156N"]
  GBPUSD=X: ["fred:IR3TIB01GBM156N", "fred:IR3TIB01USM156N"]
  AUDUSD=X: ["fred:IR3TIB01AUM156N", "fred:IR3TIB01USM156N"]
  JPY=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01JPM156N"]
  CAD=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01CAM156N"]
  CHF=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01CHM156N"]
regola: carry
parametri: {ribilancio: 21}
prove:
  primi: [1, 2]
direzione: long_short
vol_obiettivo: 0.08
leva_max: 2.0
costi_bps: 3
dal: 2004-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 o drawdown peggiore del paniere a pesi uguali (che incassa anch'esso il carry).

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · solo 7 trade fuori campione (minimo 30); Sharpe fuori campione 0,16 sotto 0,50; Sharpe deflazionato 0,69 sotto 0,95 (può essere fortuna); Sharpe 0,16 sotto quello del confronto (0,38) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,0% | 1,1% |
| Volatilità annua | 8,3% | 2,9% |
| Sharpe | 0,16 | 0,38 |
| Max drawdown | -34,3% | -7,1% |
| Trade | 7 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-07-02 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,69 su 2 tentativi. Costi 3 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EURUSD=X, GBPUSD=X, AUDUSD=X, JPY=X, CAD=X, CHF=X, fred:IR3TIB01EZM156N, fred:IR3TIB01GBM156N, fred:IR3TIB01AUM156N, fred:IR3TIB01JPM156N, fred:IR3TIB01CAM156N, fred:IR3TIB01CHM156N, fred:IR3TIB01USM156N (i simboli con ^ sono solo segnali); storia comune dal 2006-05-16. Esposizione lorda media 1,21, rotazione annua 4,09 volte il capitale, volatilità obiettivo 8,0% con leva massima 2,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
