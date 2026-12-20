# Ritorno di breve sulla watchlist del desk (comprare i peggiori della settimana)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,79 contro 1,16 dopo 1.446 trade)

## In una riga
Ogni settimana compra i 3-5 titoli della watchlist che sono scesi di più negli ultimi 5 giorni, solo se sopra la loro
media a 200 giorni, e li tiene una settimana.

## Cosa si dice online
Il ritorno di breve cross-section (Jegadeesh 1990; Lehmann 1990) è forte nei titoli singoli ma costoso; filtrato per
tendenza di lungo periodo è una versione «compra la debolezza dei vincenti» usata dai practitioner.

## L'idea
Stessi 20 titoli USA della watchlist del momento, stesso limite forte di selezione. Regola `ritorno_breve` (nuova),
costi 10 pb per cambio.

```backtest
universo: [NVDA, AVGO, MSFT, AAOI, TER, SSYS, KTOS, ETN, BWXT, RIGL, TSM, MU, AMD, GOOGL, AMZN, META, ORCL, LLY, MARA, GILT]
regola: ritorno_breve
parametri: {finestra: 5, ribilancio: 5, media: 200}
prove:
  primi: [3, 5]
direzione: long
costi_bps: 10
```

## Cosa la smentirebbe
Sharpe non vicino ai 20 titoli a pesi uguali o drawdown non migliore dopo i costi.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,79 sotto quello del confronto (1,16) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 23,7% | 34,9% |
| Volatilità annua | 34,4% | 29,7% |
| Sharpe | 0,79 | 1,16 |
| Max drawdown | -45,4% | -42,3% |
| Trade | 1446 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2016-05-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo NVDA, AVGO, MSFT, AAOI, TER, SSYS, KTOS, ETN, BWXT, RIGL, TSM, MU, AMD, GOOGL, AMZN, META, ORCL, LLY, MARA, GILT (i simboli con ^ sono solo segnali); storia comune dal 2013-09-26. Esposizione lorda media 1,00, rotazione annua 63,40 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
