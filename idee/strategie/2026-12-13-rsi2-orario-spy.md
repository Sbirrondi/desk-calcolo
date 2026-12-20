# RSI a 2 barre orarie sullo S&P 500 (intraday)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,64 contro 0,82, drawdown -4%, 72 trade in 2 anni, ultimo blocco negativo; storia oraria corta)

## In una riga
La RSI2 di ritorno alla media su barre di un'ora invece che di un giorno: compra dopo 2-3 ore di forte calo se il
prezzo è sopra la media delle ultime 200 ore, esce al rimbalzo. Trade di poche ore.

## Cosa si dice online
Il ritorno alla media infragiornaliero degli indici USA è documentato (es. Heston, Korajczyk e Sadka, «Intraday
patterns in the cross-section of stock returns», JF 2010), ma è piccolo e i costi lo mangiano facilmente. Limite
dichiarato: Yahoo dà le barre orarie solo per gli ultimi 730 giorni, quindi il verdetto può essere al massimo «da
rivedere».

## L'idea
Barre orarie SPY, regola `rsi_ritorno`, costi 2 pb per cambio (SPY ha spread di un centesimo).

```backtest
ticker: SPY
barre: ora
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200}
prove:
  entrata: [5, 10]
  uscita: [60, 70]
direzione: long
costi_bps: 2
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 dopo i costi.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe deflazionato 0,81 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 2,8% | 12,0% |
| Volatilità annua | 4,1% | 16,4% |
| Sharpe | 0,71 | 0,77 |
| Max drawdown | -3,8% | -19,0% |
| Trade | 72 | 1 |
| Esposizione | 10,8% | 100,0% |

Periodo fuori campione 2024-08-14 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,81 su 4 tentativi. Costi 2 bps per cambio, tasso privo di rischio zero. Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 2,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
