# Tendenza sulle valute emergenti (lungo e corto contro dollaro)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,07, drawdown -92%: tendenza lunga e corta sulle emergenti non regge; i cambi Yahoo delle emergenti hanno anche salti sospetti)

## In una riga
Lungo le valute emergenti che si rafforzano contro il dollaro, corto quelle che si indeboliscono, pesi a volatilità
inversa; il carry da solo era stato scartato, qui si prova la tendenza.

## Cosa si dice online
Il momento nelle valute funziona meglio fuori dal G10 (Menkhoff, Sarno, Schmeling e Schrimpf 2012, «Currency
momentum strategies»), con costi di transazione più alti.

## L'idea
Coppie Yahoo quotate in valuta per dollaro (MXN=X…): la regola `tendenza` lunga/corta è simmetrica, quindi il segno
della quotazione non conta. Carry non incluso (dichiarato: il differenziale di tasso non si incassa qui). Costi 10 pb.

```backtest
universo: [MXN=X, ZAR=X, PLN=X, HUF=X, CZK=X, KRW=X, TRY=X, BRL=X, INR=X, IDR=X]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  finestra: [126, 252]
direzione: long_short
costi_bps: 10
```

## Cosa la smentirebbe
Sharpe sotto 0,5 o non vicino al paniere a pesi uguali.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,07 sotto 0,50; Sharpe deflazionato 0,60 sotto 0,95 (può essere fortuna); Sharpe 0,07 sotto quello del confronto (0,48) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -8,5% | 12,5% |
| Volatilità annua | 35,8% | 31,9% |
| Sharpe | 0,07 | 0,48 |
| Max drawdown | -92,2% | -19,5% |
| Trade | 796 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-06-02 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,60 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo MXN=X, ZAR=X, PLN=X, HUF=X, CZK=X, KRW=X, TRY=X, BRL=X, INR=X, IDR=X (i simboli con ^ sono solo segnali); storia comune dal 2006-03-24. Esposizione lorda media 1,00, rotazione annua 11,20 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
