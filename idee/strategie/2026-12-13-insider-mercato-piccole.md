# Acquisti degli insider di tutto il mercato come segnale sulle piccole USA
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,34 contro 0,55 su IWM)

## In una riga
Quando gli insider di tutto il mercato USA comprano molto più del solito (come a fine 2008 o a marzo 2020), si
compra il Russell 2000; si esce quando tornano nella norma.

## Cosa si dice online
Gli acquisti aggregati degli insider anticipano il rendimento del mercato nei mesi successivi (Seyhun 1988 e 1992;
Lakonishok e Lee 2001), più sulle piccole. Lo si legge anche come sentiment «di chi sa».

## L'idea
Universo [IWM, insider:MERCATO]: la serie conta gli acquisti di insider depositati negli ultimi 30 giorni in tutto il
mercato. Regola `segnale_soglia` (z sulla storia di un anno, con isteresi), costi 5 pb. Archivio SEC fino al
31/3/2026.

```backtest
universo: [IWM, "insider:MERCATO"]
regola: segnale_soglia
parametri: {finestra: 252, uscita: 0.0, verso: 1}
prove:
  media: [5, 21]
  entrata: [0.5, 1.0]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al compra e tieni IWM o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,34 sotto 0,50; Sharpe deflazionato 0,82 sotto 0,95 (può essere fortuna); Sharpe 0,34 sotto quello del confronto (0,55) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,6% | 10,1% |
| Volatilità annua | 12,9% | 21,9% |
| Sharpe | 0,34 | 0,55 |
| Max drawdown | -37,5% | -41,1% |
| Trade | 43 | 1 |
| Esposizione | 29,4% | 100,0% |

Periodo fuori campione 2010-01-20 → 2026-04-08 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,82 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo IWM, insider:MERCATO (i simboli con ^ sono solo segnali); storia comune dal 2006-01-02. Esposizione lorda media 0,29, rotazione annua 5,06 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
