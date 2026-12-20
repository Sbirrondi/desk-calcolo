# Momento tra asset class con la volatilità sotto controllo
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,47, peggio della versione base)

## In una riga
Il momento tra asset class (da rivedere: Sharpe 0,58 contro 0,67 dei pesi uguali) con l'esposizione scalata verso il
10% di volatilità annua.

## Cosa si dice online
Barroso e Santa-Clara («Momentum has its moments», JFE 2015) e Daniel e Moskowitz (2016) mostrano che il momento
perde soprattutto nei periodi di volatilità alta: scalare l'esposizione sulla volatilità recente quasi raddoppia lo
Sharpe del momento azionario. Qui lo proviamo sulle asset class.

## L'idea
Stesso blocco della versione base, con `vol_obiettivo: 0.10` e leva massima 1 (si può solo ridurre).

```backtest
universo: [SPY, EFA, EEM, IWM, TLT, IEF, GLD, DBC, VNQ]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21}
prove:
  finestra: [126, 252]
  primi: [2, 3]
direzione: long
vol_obiettivo: 0.10
leva_max: 1.0
costi_bps: 10
dal: 2006-03-01
```

## Cosa la smentirebbe
Sharpe non migliore della versione base.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,47 sotto 0,50; Sharpe deflazionato 0,92 sotto 0,95 (può essere fortuna); Sharpe 0,47 sotto quello del confronto (0,67) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 4,4% | 7,0% |
| Volatilità annua | 10,4% | 11,1% |
| Sharpe | 0,47 | 0,67 |
| Max drawdown | -24,6% | -22,9% |
| Trade | 152 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-04-27 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,92 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 20,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, EFA, EEM, IWM, TLT, IEF, GLD, DBC, VNQ (i simboli con ^ sono solo segnali); storia comune dal 2006-03-01. Esposizione lorda media 0,81, rotazione annua 6,53 volte il capitale, volatilità obiettivo 10,0% con leva massima 1,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
