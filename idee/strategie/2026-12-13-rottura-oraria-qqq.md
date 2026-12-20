# Rottura dei massimi orari sul Nasdaq 100 (intraday)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe -0,24: nell'intraday orario la rottura perde)

## In una riga
Seguire le rotture dei massimi e dei minimi delle ultime 20-50 ore sul QQQ, lunghi e corti: il contrario della RSI
oraria, per vedere se nell'intraday vince la tendenza o il ritorno alla media.

## Cosa si dice online
Gao, Han, Li e Zhou («Market intraday momentum», JFE 2018) trovano che la prima mezz'ora predice l'ultima; i
trader di rotture intraday sono molti sui forum, quasi sempre senza conti dei costi. Limite: 730 giorni di barre.

## L'idea
Regola `rottura` su barre orarie, entrata 20 o 50 ore, uscita 10 ore, costi 2 pb.

```backtest
ticker: QQQ
barre: ora
regola: rottura
parametri: {uscita: 10}
prove:
  entrata: [20, 50]
direzione: long_short
costi_bps: 2
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,24 sotto 0,50; Sharpe deflazionato 0,35 sotto 0,95 (può essere fortuna); Sharpe -0,24 sotto quello del confronto (0,73) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | -4,8% | 15,0% |
| Volatilità annua | 15,5% | 22,8% |
| Sharpe | -0,24 | 0,73 |
| Max drawdown | -25,7% | -22,9% |
| Trade | 113 | 1 |
| Esposizione | 48,7% | 100,0% |

Periodo fuori campione 2024-08-14 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,35 su 2 tentativi. Costi 2 bps per cambio, tasso privo di rischio zero. Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 2,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
