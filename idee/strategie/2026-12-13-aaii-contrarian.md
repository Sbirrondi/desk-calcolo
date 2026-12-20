# Sentiment AAII contrarian sullo S&P 500
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,32 contro 0,49; meno drawdown ma solo perché sta fuori il 74% del tempo)

## In una riga
Quando nel sondaggio settimanale degli investitori privati americani (AAII) i ribassisti superano di molto i
rialzisti, si compra SPY; si esce quando il pessimismo rientra.

## Cosa si dice online
Fisher e Statman (2000) e Brown e Cliff (2005) trovano che il sentiment dei privati è un indicatore contrarian a
medio termine; l'effetto è debole sul breve. È il proxy storico gratuito del sensore di sentiment social del desk
(StockTwits non ha uno storico gratuito).

## L'idea
Universo [SPY, aaii:spread] (rialzisti meno ribassisti, dal 1987; si usa dal giorno dopo l'uscita). Regola
`segnale_soglia` con verso -1 (si compra quando lo spread è molto sotto la media), costi 5 pb.

```backtest
universo: [SPY, "aaii:spread"]
regola: segnale_soglia
parametri: {finestra: 252, uscita: 0.0, verso: -1}
prove:
  media: [5, 21]
  entrata: [1.0, 1.5]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al compra e tieni o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,32 sotto 0,50; Sharpe deflazionato 0,93 sotto 0,95 (può essere fortuna); Sharpe 0,32 sotto quello del confronto (0,49) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,9% | 7,8% |
| Volatilità annua | 10,9% | 18,9% |
| Sharpe | 0,32 | 0,49 |
| Max drawdown | -39,7% | -55,2% |
| Trade | 40 | 1 |
| Esposizione | 26,1% | 100,0% |

Periodo fuori campione 1999-11-09 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,93 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 35,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, aaii:spread (i simboli con ^ sono solo segnali); storia comune dal 1993-01-29. Esposizione lorda media 0,26, rotazione annua 2,85 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
