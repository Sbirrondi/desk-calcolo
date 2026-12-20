# Carry delle valute con il filtro di tendenza
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe -0,02: il filtro di tendenza peggiora il carry)

## In una riga
Il carry delle valute, ma le valute ad alto tasso si comprano solo se sono sopra la loro media a 100-200 giorni:
il filtro dovrebbe evitare i crolli del carry, che arrivano quando la valuta è già in discesa.

## Cosa si dice online
Unire carry e momento è la ricetta più comune per difendere il carry dai crolli (Menkhoff, Sarno, Schmeling e
Schrimpf, «Carry trades and global FX volatility», JF 2012; Asness, Moskowitz e Pedersen 2013).

## L'idea
Come il [carry semplice](2026-12-13-carry-valute.md), con `media` 100 o 200 sui lunghi.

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
parametri: {ribilancio: 21, primi: 2}
prove:
  media: [100, 200]
direzione: long_short
vol_obiettivo: 0.08
leva_max: 2.0
costi_bps: 3
dal: 2004-01-01
```

## Cosa la smentirebbe
Nessun miglioramento del drawdown rispetto al carry semplice.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,02 sotto 0,50; Sharpe deflazionato 0,46 sotto 0,95 (può essere fortuna); Sharpe -0,02 sotto quello del confronto (0,38) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -0,5% | 1,1% |
| Volatilità annua | 8,5% | 2,9% |
| Sharpe | -0,02 | 0,38 |
| Max drawdown | -45,6% | -7,1% |
| Trade | 54 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-07-02 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,46 su 2 tentativi. Costi 3 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EURUSD=X, GBPUSD=X, AUDUSD=X, JPY=X, CAD=X, CHF=X, fred:IR3TIB01EZM156N, fred:IR3TIB01GBM156N, fred:IR3TIB01AUM156N, fred:IR3TIB01JPM156N, fred:IR3TIB01CAM156N, fred:IR3TIB01CHM156N, fred:IR3TIB01USM156N (i simboli con ^ sono solo segnali); storia comune dal 2006-05-16. Esposizione lorda media 1,35, rotazione annua 7,19 volte il capitale, volatilità obiettivo 8,0% con leva massima 2,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
