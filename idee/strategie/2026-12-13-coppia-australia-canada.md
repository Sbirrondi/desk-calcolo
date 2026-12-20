# Coppia Australia-Canada (EWA/EWC)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,18 fuori campione dal 2005: la coppia classica non rende più)

## In una riga
Due borse di materie prime che si muovono insieme: comprare quella rimasta indietro e vendere quella andata avanti
quando la distanza supera 1,5-2 deviazioni standard, chiudere quando rientra.

## Cosa si dice online
- È l'esempio classico di coppia cointegrata nel libro di Ernie Chan (*Algorithmic Trading*, 2013). Gatev,
  Goetzmann e Rouwenhorst (RFS 2006) trovano rendimenti dei pairs in calo dopo gli anni '90; Do e Faff (2010)
  confermano il calo.
- Il rischio vero è la rottura della relazione (es. 2014-2015 con il crollo del petrolio, che pesa più sul Canada).

## L'idea
Beta e z-score su 60 o 120 sedute (beta di oggi applicato a tutta la finestra), entrata a 1,5 o 2, uscita a 0,5,
arresto a 4. Pesi lordi 1, sempre una gamba lunga e una corta (serve lo scoperto). Costi 10 pb per lato.

```backtest
universo: [EWA, EWC]
regola: coppia
parametri: {uscita: 0.5, arresto: 4}
prove:
  finestra: [60, 120]
  entrata: [1.5, 2.0]
direzione: long_short
costi_bps: 10
dal: 2000-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5: sarebbe la conferma che la coppia è stata «arbitrata via».

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,18 sotto 0,50; Sharpe deflazionato 0,68 sotto 0,95 (può essere fortuna); Sharpe 0,18 sotto quello del confronto (0,43) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 0,9% | 7,7% |
| Volatilità annua | 5,8% | 23,2% |
| Sharpe | 0,18 | 0,43 |
| Max drawdown | -21,8% | -62,8% |
| Trade | 184 | 1 |
| Esposizione | 35,7% | 100,0% |

Periodo fuori campione 2005-05-25 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,68 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EWA, EWC (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,36, rotazione annua 9,16 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
