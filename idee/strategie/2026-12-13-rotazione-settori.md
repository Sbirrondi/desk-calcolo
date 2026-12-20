# Rotazione dei settori USA per momento
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (con la soglia più severa scelta da il PM il 13/12: Sharpe 0,51 contro 0,66 dei pesi uguali)

## In una riga
Ogni mese tenere i 3 settori dello S&P 500 (ETF Select Sector) più forti degli ultimi 6-12 mesi.

## Cosa si dice online
- Il momento industriale (Moskowitz e Grinblatt, Journal of Finance 1999) spiega una buona parte del momento dei
  singoli titoli; un lavoro del dicembre 2024 ([arXiv 2412.14361](https://arxiv.org/html/2412.14361v1)) lo ritrova su
  un secolo di dati con test robusti.
- Sui 9 settori «storici» lo spread tra il migliore e il peggiore è più piccolo che sulle 48 industrie dei paper:
  ci aspettiamo un vantaggio modesto.

## L'idea
Rendimento da 12 o 6 mesi fa a un mese fa, primi 3, pesi uguali, ribilancio ogni 21 sedute. Solo lunghi.

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21, primi: 3}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 1999-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione non migliore dei pesi uguali dei 9 settori.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,51 sotto quello del confronto (0,66) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,9% | 10,8% |
| Volatilità annua | 18,1% | 18,0% |
| Sharpe | 0,51 | 0,66 |
| Max drawdown | -46,8% | -52,5% |
| Trade | 230 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2004-08-06 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (i simboli con ^ sono solo segnali); storia comune dal 1999-01-04. Esposizione lorda media 1,00, rotazione annua 6,78 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
