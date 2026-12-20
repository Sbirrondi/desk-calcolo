# Piccole USA (Russell 2000) solo sopra la media, altrimenti Treasury
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,34 contro 0,59, drawdown -44% contro -27%: sulle piccole il filtro di tendenza entra ed esce in perdita)

## In una riga
Russell 2000 (IWM) quando è sopra la sua media a 150-200 giorni, Treasury a 7-10 anni (IEF) quando è sotto.

## Cosa si dice online
Il filtro di tendenza sulle piccole riduce i crolli più che sulle grandi, perché le piccole hanno ribassi più lunghi
e profondi (Faber 2007; Antonacci). Il desk ha promosso lo stesso schema su TQQQ.

## L'idea
Regola `regime_macro` con la sola media di prezzo, costi 5 pb.

```backtest
universo: [IWM, IEF]
regola: regime_macro
parametri: {rischio: IWM, rifugio: IEF, soglia: 1.0}
prove:
  media: [150, 200]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino a IWM+IEF a pesi uguali o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,34 sotto 0,50; Sharpe deflazionato 0,92 sotto 0,95 (può essere fortuna); Sharpe 0,34 sotto quello del confronto (0,59) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 4,1% | 6,5% |
| Volatilità annua | 15,8% | 11,9% |
| Sharpe | 0,34 | 0,59 |
| Max drawdown | -44,2% | -27,2% |
| Trade | 210 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-06-13 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,92 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 24,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo IWM, IEF (i simboli con ^ sono solo segnali); storia comune dal 2002-07-30. Esposizione lorda media 1,00, rotazione annua 21,47 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
