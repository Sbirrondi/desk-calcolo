# Put/call delle azioni contrarian sullo S&P 500
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (20 trade, Sharpe 0,48 contro 0,93; archivio CBOE fermo al 2019)

## In una riga
Quando il rapporto put/call delle opzioni su azioni sale molto sopra la media (paura), si compra SPY; si esce quando
torna nella norma.

## Cosa si dice online
Il put/call è un indicatore di sentiment contrarian classico; Pan e Poteshman (2006) trovano contenuto informativo
nei volumi di put, e diversi studi di practitioner vedono rendimenti migliori dopo picchi del put/call azionario. È il
proxy storico del sensore «put/call anomali» del desk (che lavora sul singolo titolo).

## L'idea
Universo [SPY, cboe:equitypc] (archivio CBOE gratuito: **si ferma a ottobre 2019**, quindi niente paper trading con
questa fonte). Regola `segnale_soglia`, costi 5 pb.

```backtest
universo: [SPY, "cboe:equitypc"]
regola: segnale_soglia
parametri: {finestra: 252, uscita: 0.0, verso: 1}
prove:
  media: [5, 10]
  entrata: [1.0, 1.5]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al compra e tieni o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · solo 20 trade fuori campione (minimo 30); Sharpe fuori campione 0,48 sotto 0,50; Sharpe deflazionato 0,90 sotto 0,95 (può essere fortuna); Sharpe 0,48 sotto quello del confronto (0,93) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 4,1% | 13,4% |
| Volatilità annua | 9,3% | 14,7% |
| Sharpe | 0,48 | 0,93 |
| Max drawdown | -16,1% | -19,3% |
| Trade | 20 | 1 |
| Esposizione | 20,6% | 100,0% |

Periodo fuori campione 2009-06-05 → 2019-10-14 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,90 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, cboe:equitypc (i simboli con ^ sono solo segnali); storia comune dal 2006-11-02. Esposizione lorda media 0,21, rotazione annua 3,73 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
