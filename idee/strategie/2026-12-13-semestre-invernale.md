# Semestre invernale sugli indici azionari (novembre → aprile)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (drawdown -34% contro -55%, ma Sharpe 0,45 contro 0,58)

## In una riga
Azioni solo da novembre ad aprile, liquidità da maggio a ottobre («Sell in May», o effetto Halloween).

## Cosa si dice online
Bouman e Jacobsen (AER 2002) lo trovano in 36 mercati su 37; Jacobsen e Zhang (2018) su 300 anni di dati UK lo
confermano. Critica nota: gran parte del vantaggio è minore rischio, non più rendimento.

## L'idea
Regola `calendario`, pesi uguali su SPY, QQQ, DIA, IWM, EFA; costi 5 pb.

```backtest
universo: [SPY, QQQ, DIA, IWM, EFA]
regola: calendario
parametri: {inizio: "11-01"}
prove:
  fine: ["04-30", "05-31"]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino a quello del compra e tieni o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,45 sotto 0,50; Sharpe 0,45 sotto quello del confronto (0,58) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 5,8% | 10,1% |
| Volatilità annua | 15,0% | 20,0% |
| Sharpe | 0,45 | 0,58 |
| Max drawdown | -34,3% | -55,2% |
| Trade | 105 | 1 |
| Esposizione | 51,1% | 100,0% |

Periodo fuori campione 2006-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,97 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, QQQ, DIA, IWM, EFA (i simboli con ^ sono solo segnali); storia comune dal 2001-08-27. Esposizione lorda media 0,51, rotazione annua 2,03 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
