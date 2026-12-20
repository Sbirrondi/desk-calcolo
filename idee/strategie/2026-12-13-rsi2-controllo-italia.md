# RSI a 2 giorni: controllo sulla borsa italiana (EWI)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: controllo debole (Sharpe 0,27, drawdown -14% contro -70%)

## In una riga
La regola RSI2 promossa sullo S&P 500, senza ritocchi, sull'ETF della borsa italiana: un mercato più volatile e più
bancario, dove il ritorno alla media di breve potrebbe essere più forte.

## Cosa si dice online
Il ritorno alla media di breve tende a essere più marcato nei mercati meno efficienti e più volatili; l'Italia è
anche il mercato di casa di il PM. Un solo tentativo, parametri presi da SPY (dichiarato).

## L'idea
Vedi [la strategia su SPY](2026-12-13-rsi2-sp500.md).

```backtest
ticker: EWI
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 10
dal: 1997-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,3.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,27 sotto 0,50; Sharpe deflazionato 0,91 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 1,9% | 5,9% |
| Volatilità annua | 8,2% | 26,7% |
| Sharpe | 0,27 | 0,35 |
| Max drawdown | -14,1% | -70,4% |
| Trade | 148 | 1 |
| Esposizione | 13,0% | 100,0% |

Periodo fuori campione 2002-12-27 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,91 su 1 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 29,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
