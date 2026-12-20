# Ritorno del gap d'apertura su QQQ (barre orarie)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe -0,91: su QQQ il gap prosegue invece di chiudersi)

## In una riga
Se QQQ apre con un gap e la prima ora chiude ancora lontano dalla chiusura di ieri, si scommette sul riempimento del
gap fino alla chiusura della seduta; mai posizioni la notte.

## Cosa si dice online
I gap piccoli degli indici tendono a riempirsi nella seduta, quelli grandi meno (studi di practitioner, es.
Quantified Strategies; in letteratura il ritorno alla media infragiornaliero è debole e sensibile ai costi). Limite
dichiarato: Yahoo dà le barre orarie solo per 730 giorni, quindi il verdetto può essere al massimo «da rivedere».

## L'idea
Regola `gap_ritorno` (nuova): segnale alla chiusura della prima barra (10:30 New York), posizione dalla barra dopo
fino alla chiusura; lungo sui gap in giù, corto sui gap in su. Costi 2 pb.

```backtest
ticker: QQQ
barre: ora
regola: gap_ritorno
prove:
  soglia: [0.3, 0.5, 1.0]
direzione: long_short
costi_bps: 2
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 dopo i costi o meno di 30 trade.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,91 sotto 0,50; Sharpe deflazionato 0,06 sotto 0,95 (può essere fortuna); Sharpe -0,91 sotto quello del confronto (0,73) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | -10,8% | 15,0% |
| Volatilità annua | 11,7% | 22,8% |
| Sharpe | -0,91 | 0,73 |
| Max drawdown | -25,6% | -22,9% |
| Trade | 210 | 1 |
| Esposizione | 30,7% | 100,0% |

Periodo fuori campione 2024-08-14 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,06 su 3 tentativi. Costi 2 bps per cambio, tasso privo di rischio zero. Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 2,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
