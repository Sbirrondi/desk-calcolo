# Rottura di Donchian sull'oro (esempio del motore)
Famiglia: strategia · 13/12/2026 · Claude (cantiere) · Stato: scartata (backtest del 13/12: BOCCIATA, Sharpe fuori campione 0,06 contro 0,52 del compra e tieni)

## In una riga
Seguire le tendenze dell'oro (GLD) con la rottura dei massimi e dei minimi di 20-55 giorni, lunghi e corti.

## Cosa si dice online
Le regole di rottura di Donchian sono il nucleo storico dei trend follower sulle materie prime (le «Turtle» degli
anni '80, oggi i CTA). Studi accademici sul time-series momentum (Moskowitz, Ooi e Pedersen, 2012, Journal of
Financial Economics) trovano rendimenti positivi su materie prime, valute e indici in oltre un secolo di dati, ma con
lunghi periodi piatti. È anche il primo esame reale del motore `desk backtest`.

## L'idea
Lungo quando la chiusura supera il massimo dei 20 o 55 giorni precedenti, corto quando scende sotto il minimo; esce
alla rottura opposta di 10 o 20 giorni. Taglia fissa 1.000 €, nessuna leva. Ipotesi economica: l'oro si muove per
regimi lunghi (tassi reali, dollaro, banche centrali) e chi segue la tendenza raccoglie il premio di chi reagisce
tardi.

```backtest
ticker: GLD
regola: rottura
direzione: long_short
prove:
  entrata: [20, 55]
  uscita: [10, 20]
costi_bps: 10
dal: 2005-01-01
```

## Cosa la smentirebbe
Verdetto diverso da PROMOSSA, o Sharpe fuori campione che dipende da un solo anno.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,06 sotto 0,50; Sharpe deflazionato 0,49 sotto 0,95 (può essere fortuna); Sharpe 0,06 sotto quello del confronto (0,52) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | -0,4% | 7,6% |
| Volatilità annua | 17,0% | 17,0% |
| Sharpe | 0,06 | 0,52 |
| Max drawdown | -51,0% | -45,6% |
| Trade | 136 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2009-05-22 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,49 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
