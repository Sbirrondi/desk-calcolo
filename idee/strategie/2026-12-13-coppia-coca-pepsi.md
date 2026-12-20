# Coppia Coca-Cola / PepsiCo
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,04, come atteso per il controllo negativo)

## In una riga
Comprare la bevanda rimasta indietro e vendere l'altra quando la distanza esce dalla norma, chiudere al rientro.

## Cosa si dice online
La coppia più citata nei manuali; proprio per questo ci aspettiamo che non funzioni più. La teniamo come
«controllo negativo» del motore: se passasse, sospetteremmo il motore prima della coppia.

## L'idea
Stessa regola della coppia Australia-Canada.

```backtest
universo: [KO, PEP]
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
Il contrario del solito: una promozione andrebbe verificata a mano.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,04 sotto 0,50; Sharpe deflazionato 0,39 sotto 0,95 (può essere fortuna); Sharpe 0,04 sotto quello del confronto (0,59) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 0,0% | 8,9% |
| Volatilità annua | 6,6% | 16,9% |
| Sharpe | 0,04 | 0,59 |
| Max drawdown | -24,6% | -39,9% |
| Trade | 293 | 1 |
| Esposizione | 44,8% | 100,0% |

Periodo fuori campione 2005-05-25 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,39 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo KO, PEP (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,45, rotazione annua 14,89 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
