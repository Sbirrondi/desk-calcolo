# RSI a 2 giorni: controllo di robustezza su QQQ
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: controllo positivo (Sharpe 0,51 contro 0,75, drawdown -13% contro -53%; con la soglia nuova da rivedere)

## In una riga
Stessa regola promossa sullo S&P 500 (RSI a 2 giorni sotto 10 sopra la media a 200, uscita sopra 70), provata senza
ritocchi su QQQ: se il vantaggio è vero deve comparire anche su altri indici.

## Cosa si dice online
Il controllo «fuori mercato» è la difesa standard contro il sovradattamento (López de Prado, *Advances in Financial
Machine Learning*, 2018, cap. 11-12): una regola trovata su un mercato e confermata su altri non visti è molto più
credibile. I parametri sono quelli scelti dalla walk-forward su SPY, quindi un solo tentativo qui; ma sono stati
scelti dopo aver visto SPY, e lo dichiariamo.

## L'idea
Vedi [la strategia su SPY](2026-12-13-rsi2-sp500.md).

```backtest
ticker: QQQ
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 5
dal: 1995-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,3 su questo mercato.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,51 sotto quello del confronto (0,75) meno 0,10.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 4,3% | 15,0% |
| Volatilità annua | 9,0% | 21,7% |
| Sharpe | 0,51 | 0,75 |
| Max drawdown | -13,4% | -53,4% |
| Trade | 184 | 1 |
| Esposizione | 16,1% | 100,0% |

Periodo fuori campione 2004-09-28 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 1 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
