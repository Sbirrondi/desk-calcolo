# Seduta prima dei festivi sugli indici USA
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: da rivedere (0,43 di Sharpe stando nel mercato solo il 7% dei giorni: rende 1,9% l’anno con drawdown -10%; utile come aggiunta, non da sola)

## In una riga
Lunghi su SPY, QQQ e IWM solo nella seduta (o nelle due sedute) che precede un giorno di borsa chiusa infrasettimanale.

## Cosa si dice online
Ariel (JF 1990) e Kim e Park (JFQA 1994): i rendimenti prima dei festivi valgono molte volte quelli di un giorno
normale. Studi recenti (es. Meneu e Pardo) lo trovano più debole dopo gli anni '90. Rischio: pochi giorni l'anno
(circa 9), quindi pochi trade e Sharpe basso rispetto al compra e tieni per la poca esposizione.

## L'idea
Regola `prefestivi`: un giorno feriale senza seduta tra due sedute è un festivo; lunghi a pesi uguali nelle `sedute`
precedenti. Costi 3 pb (ETF molto liquidi). La fine mese non si riprova: «inizio mese» è già stata scartata per i costi.

```backtest
universo: [SPY, QQQ, IWM]
regola: prefestivi
prove:
  sedute: [1, 2]
direzione: long
costi_bps: 3
```

## Cosa la smentirebbe
Meno di 30 trade fuori campione o Sharpe lontano dal compra e tieni.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,43 sotto 0,50; Sharpe 0,43 sotto quello del confronto (0,62) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,9% | 11,4% |
| Volatilità annua | 4,5% | 20,8% |
| Sharpe | 0,43 | 0,62 |
| Max drawdown | -10,0% | -54,8% |
| Trade | 588 | 1 |
| Esposizione | 7,3% | 100,0% |

Periodo fuori campione 2005-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,95 su 2 tentativi. Costi 3 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, QQQ, IWM (i simboli con ^ sono solo segnali); storia comune dal 2000-05-26. Esposizione lorda media 0,07, rotazione annua 18,50 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
