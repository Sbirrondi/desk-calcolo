# RSI a 2 giorni su un paniere di 5 indici
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (il motore la promuove, ma Sharpe 0,56 non migliora la RSI2 sul solo SPY, 0,59: il paniere non aggiunge)

## In una riga
La RSI2 su SPY, QQQ, DIA, IWM ed EFA insieme, con un quinto del capitale per indice: più segnali, meno tempo in
liquidità, rischio diviso.

## Cosa si dice online
La regola è positiva su tutti e cinque gli indici presi da soli (Sharpe 0,28-0,59, controlli del 13/12), ma investita
solo il 13-16% del tempo. Combinare segnali poco correlati nel tempo è il modo standard per alzare lo Sharpe di
strategie a bassa esposizione (es. Grinold e Kahn, legge fondamentale della gestione attiva).

## L'idea
Regola `paniere_rsi`: ogni indice usa la sua quota di 1/5 quando la sua RSI2 è sotto 10 sopra la media a 200, esce
sopra 70. Esecuzione alla chiusura (i portafogli non hanno ancora l'opzione apertura). Un tentativo.

```backtest
universo: [SPY, QQQ, DIA, IWM, EFA]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 5
dal: 2001-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione non migliore della RSI2 sul solo SPY.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,4% | 10,1% |
| Volatilità annua | 6,3% | 20,0% |
| Sharpe | 0,56 | 0,58 |
| Max drawdown | -14,9% | -55,2% |
| Trade | 760 | 1 |
| Esposizione | 30,7% | 100,0% |

Periodo fuori campione 2006-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 1 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, QQQ, DIA, IWM, EFA (i simboli con ^ sono solo segnali); storia comune dal 2001-08-27. Esposizione lorda media 0,15, rotazione annua 15,05 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
