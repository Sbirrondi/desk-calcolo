# Rotazione tra le borse europee per momento (Italia inclusa)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,49 contro 0,48 dei pesi uguali, stesso drawdown -62%: non aggiunge)

## In una riga
Ogni mese tenere le 3 borse europee più forti (Italia, Germania, Francia, Spagna, Regno Unito, Olanda, Svizzera,
Svezia) per rendimento a 6-12 mesi.

## Cosa si dice online
- Il momento tra paesi è documentato da Asness, Liew e Stevens (1997) e da Bhojraj e Swaminathan (2006). Sulle borse
  europee lo spread tra la migliore e la peggiore è ampio (Italia e Spagna contro Svizzera e Germania nelle crisi
  del debito), quindi ci aspettiamo più vantaggio che sui settori USA.
- Dati: ETF iShares MSCI per paese quotati negli USA (in dollari, dal 1996). Per il PM l'equivalente UCITS esiste per
  i principali paesi.

## L'idea
Rendimento da 12 o 6 mesi fa fino a un mese fa, primi 3 a pesi uguali, ribilancio ogni 21 sedute. Solo lunghi.

```backtest
universo: [EWI, EWG, EWQ, EWP, EWU, EWN, EWL, EWD]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21, primi: 3}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 1997-01-01
```

## Cosa la smentirebbe
Sharpe non vicino a quello dei pesi uguali o drawdown peggiore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,49 sotto 0,50.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,9% | 8,6% |
| Volatilità annua | 22,4% | 22,7% |
| Sharpe | 0,49 | 0,48 |
| Max drawdown | -62,1% | -62,3% |
| Trade | 220 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2002-12-27 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 29,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EWI, EWG, EWQ, EWP, EWU, EWN, EWL, EWD (i simboli con ^ sono solo segnali); storia comune dal 1997-01-02. Esposizione lorda media 1,00, rotazione annua 6,05 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
