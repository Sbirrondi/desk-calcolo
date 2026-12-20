# Effetto di inizio mese sullo S&P 500
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,25 e 1,8% annuo dopo i costi: 24 cambi l'anno mangiano il vantaggio)

## In una riga
Stare sullo S&P 500 solo dall'ultima seduta del mese alle prime tre del mese seguente (circa 4-5 sedute su 21),
liquidi nel resto del mese.

## Cosa si dice online
- Ariel (1987), Lakonishok e Smidt (1988), McConnell e Xu («Equity Returns at the Turn of the Month», FAJ 2008):
  quasi tutto il rendimento delle azioni USA si concentra intorno al cambio di mese, per i flussi di stipendi, fondi
  pensione e ribilanci. È una delle stagionalità più robuste, ma molto conosciuta.
- Rischio: i costi. Circa 24 cambi l'anno a 10 pb = 2,4% annuo; il vantaggio deve superarli.

## L'idea
Ultime 1-2 sedute del mese più le prime 3. Solo lunghi, 1.000 €.

```backtest
universo: [SPY]
regola: svolta_mese
parametri: {dopo: 3}
prove:
  prima: [1, 2]
direzione: long
costi_bps: 10
dal: 1995-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 dopo i costi o dipendente dagli anni '90.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,25 sotto 0,50; Sharpe deflazionato 0,85 sotto 0,95 (può essere fortuna); Sharpe 0,25 sotto quello del confronto (0,55) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,8% | 8,9% |
| Volatilità annua | 8,9% | 19,0% |
| Sharpe | 0,25 | 0,55 |
| Max drawdown | -24,5% | -55,2% |
| Trade | 310 | 1 |
| Esposizione | 24,0% | 100,0% |

Periodo fuori campione 2001-05-16 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,85 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 31,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY (i simboli con ^ sono solo segnali); storia comune dal 1995-01-03. Esposizione lorda media 0,24, rotazione annua 24,25 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
