# Ritorno del gap d'apertura su SPY (barre orarie)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,36, 85 trade in 2 anni)

## In una riga
Se SPY apre con un gap e la prima ora chiude ancora lontano dalla chiusura di ieri, si scommette sul riempimento del
gap fino alla chiusura della seduta; mai posizioni la notte.

## Cosa si dice online
I gap piccoli degli indici tendono a riempirsi nella seduta, quelli grandi meno (studi di practitioner, es.
Quantified Strategies; in letteratura il ritorno alla media infragiornaliero è debole e sensibile ai costi). Limite
dichiarato: Yahoo dà le barre orarie solo per 730 giorni, quindi il verdetto può essere al massimo «da rivedere».

## L'idea
Regola `gap_ritorno` (nuova): segnale alla chiusura della prima barra (10:30 New York), posizione dalla barra dopo
fino alla chiusura; lungo sui gap in giù, corto sui gap in su. Costi 2 pb.

```backtest
ticker: SPY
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

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,36 sotto 0,50; Sharpe deflazionato 0,60 sotto 0,95 (può essere fortuna); Sharpe 0,36 sotto quello del confronto (0,77) meno 0,10.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 2,2% | 12,0% |
| Volatilità annua | 6,6% | 16,4% |
| Sharpe | 0,36 | 0,77 |
| Max drawdown | -6,2% | -19,0% |
| Trade | 85 | 1 |
| Esposizione | 12,6% | 100,0% |

Periodo fuori campione 2024-08-14 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,60 su 3 tentativi. Costi 2 bps per cambio, tasso privo di rischio zero. Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 2,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
