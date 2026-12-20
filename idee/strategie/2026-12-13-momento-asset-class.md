# Momento relativo tra asset class (le 3 più forti del mese)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,58 contro 0,67 dei pesi uguali: nessun vantaggio dal 2010)

## In una riga
Ogni mese tenere, a pesi uguali, le 2-3 asset class (azioni USA, Europa-Giappone, emergenti, small cap, Treasury
lunghi e medi, oro, materie prime, immobiliare) con il rendimento migliore degli ultimi 6-12 mesi.

## Cosa si dice online
- È il momento cross-section applicato alle asset class: Asness, Moskowitz e Pedersen («Value and Momentum
  Everywhere», Journal of Finance 2013) lo trovano in otto mercati diversi; Faber (2007, aggiornato 2013) lo rende
  popolare come «GTAA» con gli ETF.
- Dopo la pubblicazione i rendimenti delle anomalie scendono in media del 30-50% (McLean e Pontiff, Journal of
  Finance 2016): ci aspettiamo meno di quanto dicono i paper.
- La folla lo usa soprattutto come rotazione «di moda» sui social; noi chiediamo che batta i pesi uguali fuori
  campione, al netto dei costi.

## L'idea
Rendimento da 12 (o 6) mesi fa fino a un mese fa (si salta l'ultimo mese, che tende a invertire). Ribilancio ogni 21
sedute. Taglia 1.000 € divisi sui titoli scelti, nessuna leva. Ipotesi economica: le asset class si muovono per
cicli macro lunghi e gli investitori aggiustano le allocazioni con ritardo.

```backtest
universo: [SPY, EFA, EEM, IWM, TLT, IEF, GLD, DBC, VNQ]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21}
prove:
  finestra: [126, 252]
  primi: [2, 3]
direzione: long
costi_bps: 10
dal: 2006-03-01
```

## Cosa la smentirebbe
Verdetto diverso da PROMOSSA; Sharpe fuori campione sotto quello dei pesi uguali; risultato che viene tutto dal
2008.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,2% | 7,0% |
| Volatilità annua | 13,5% | 11,1% |
| Sharpe | 0,58 | 0,67 |
| Max drawdown | -25,5% | -22,9% |
| Trade | 130 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-04-27 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,97 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 20,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, EFA, EEM, IWM, TLT, IEF, GLD, DBC, VNQ (i simboli con ^ sono solo segnali); storia comune dal 2006-03-01. Esposizione lorda media 1,00, rotazione annua 5,10 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
