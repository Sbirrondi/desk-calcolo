# Il giorno della decisione della Fed (deriva prima del FOMC)
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,32 fuori campione dal 2005, deflazionato 0,85: la deriva prima della Fed non basta dopo i costi)

## In una riga
Lunghi su SPY e QQQ solo il giorno della decisione della Fed (dalla chiusura del giorno prima), o anche il giorno prima
o quello dopo; liquidità il resto dell'anno. Otto volte l'anno, date note mesi prima.

## Cosa si dice online
Lucca e Moench («The Pre-FOMC Announcement Drift», JF 2015): dal 1994 al 2011 metà circa del premio azionario USA
arriva nelle 24 ore prima dell'annuncio. Kurov, Wolfe e Gilbert (2021) e altri lo trovano molto più debole dopo il
2015. Qui si misura chiusura su chiusura: il giorno dell'annuncio contiene anche la reazione (ore 14:00 di New York),
non solo la deriva prima.
Date: riunioni programmate dal 2000 (elenco di Hillenbrand e calendario della Fed); le riunioni straordinarie sono
escluse.

## L'idea
Regola `giorni_evento` col segnale `riunioni:FOMC`; costi 3 pb (ETF molto liquidi).

```backtest
universo: [SPY, QQQ, "riunioni:FOMC"]
regola: giorni_evento
parametri: {segnale: "riunioni:FOMC"}
prove:
  prima: [1, 2]
  dopo: [0, 1]
direzione: long
costi_bps: 3
```

## Cosa la smentirebbe
Sharpe sotto 0,5 o lontano dal compra e tieni; deriva concentrata prima del 2015.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,32 sotto 0,50; Sharpe deflazionato 0,85 sotto 0,95 (può essere fortuna); Sharpe 0,32 sotto quello del confronto (0,69) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,4% | 12,3% |
| Volatilità annua | 4,6% | 19,7% |
| Sharpe | 0,32 | 0,69 |
| Max drawdown | -10,1% | -53,7% |
| Trade | 344 | 1 |
| Esposizione | 4,6% | 100,0% |

Periodo fuori campione 2005-05-24 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,85 su 4 tentativi. Costi 3 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, QQQ, riunioni:FOMC (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,05, rotazione annua 15,41 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
