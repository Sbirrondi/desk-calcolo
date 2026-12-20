# Momento doppio: azioni USA o resto del mondo, oppure Treasury brevi
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,42 contro 0,49, ma drawdown -25% contro -41%)

## In una riga
Ogni mese stare sulle azioni (USA o resto del mondo, la più forte) solo se hanno reso più dei Treasury a 1-3 anni,
altrimenti stare sui Treasury brevi.

## Cosa si dice online
- È il «Global Equities Momentum» di Gary Antonacci (*Dual Momentum Investing*, 2014): momento relativo per scegliere
  la borsa, momento assoluto per uscire dai mercati orso. Molto seguito dai privati; le critiche (es. Allocate Smartly,
  forum Bogleheads) dicono che dal 2014 ha reso meno dello S&P 500 per i falsi segnali del 2015-2016, 2018 e 2022.
- Ci aspettiamo che il valore sia nel drawdown più basso, non nel rendimento.

## L'idea
Momento a 12 o 6 mesi, ribilancio ogni 21 sedute, un solo ETF alla volta. Rifugio: SHY (Treasury 1-3 anni).
Variante rispetto all'originale: il confronto è con SHY invece che con i T-bill, perché i T-bill come ETF (BIL)
partono solo dal 2007.

```backtest
universo: [SPY, EFA, SHY]
regola: momento_doppio
parametri: {rifugio: SHY, primi: 1, salto: 0, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 2003-01-01
```

## Cosa la smentirebbe
Meno di 30 cambi fuori campione (probabile: è una strategia lenta), oppure drawdown non migliore dei pesi uguali.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,42 sotto 0,50.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 5,1% | 5,8% |
| Volatilità annua | 14,2% | 13,3% |
| Sharpe | 0,42 | 0,49 |
| Max drawdown | -24,7% | -40,6% |
| Trade | 47 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-10-16 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,96 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 23,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, EFA, SHY (i simboli con ^ sono solo segnali); storia comune dal 2003-01-02. Esposizione lorda media 1,00, rotazione annua 4,81 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
