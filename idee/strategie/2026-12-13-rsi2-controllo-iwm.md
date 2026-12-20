# RSI a 2 giorni: controllo di robustezza su IWM
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: controllo debole (BOCCIATA con la soglia nuova: Sharpe 0,28 contro 0,44)

## In una riga
Stessa regola promossa sullo S&P 500 (RSI a 2 giorni sotto 10 sopra la media a 200, uscita sopra 70), provata senza
ritocchi su IWM: se il vantaggio è vero deve comparire anche su altri indici.

## Cosa si dice online
Il controllo «fuori mercato» è la difesa standard contro il sovradattamento (López de Prado, *Advances in Financial
Machine Learning*, 2018, cap. 11-12): una regola trovata su un mercato e confermata su altri non visti è molto più
credibile. I parametri sono quelli scelti dalla walk-forward su SPY, quindi un solo tentativo qui; ma sono stati
scelti dopo aver visto SPY, e lo dichiariamo.

## L'idea
Vedi [la strategia su SPY](2026-12-13-rsi2-sp500.md).

```backtest
ticker: IWM
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 5
dal: 1995-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,3 su questo mercato.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,28 sotto 0,50; Sharpe deflazionato 0,89 sotto 0,95 (può essere fortuna); Sharpe 0,28 sotto quello del confronto (0,44) meno 0,10.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 2,3% | 8,1% |
| Volatilità annua | 10,3% | 24,2% |
| Sharpe | 0,28 | 0,44 |
| Max drawdown | -45,1% | -58,6% |
| Trade | 155 | 1 |
| Esposizione | 14,5% | 100,0% |

Periodo fuori campione 2005-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,89 su 1 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
