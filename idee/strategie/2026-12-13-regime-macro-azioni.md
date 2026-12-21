# Regime macro: azioni o Treasury secondo condizioni finanziarie e tendenza
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: promossa → paper trading (secondo esame con il ritardo FRED per frequenza: Sharpe 0,91 contro 0,79, drawdown -20% contro -25%; il ritardo è cambiato dopo il primo esame, quindi il numero va confermato in gara)

## In una riga
Un punteggio in stile cockpit, ricostruito nel passato con dati gratuiti: condizioni finanziarie (NFCI della Fed di
Chicago), stress finanziario (St. Louis Fed) e S&P 500 sopra la media a 200 giorni. Punteggio alto: azioni (SPY);
basso: Treasury a 7-10 anni (IEF).

## Cosa si dice online
Gli indici di condizioni finanziarie anticipano i rendimenti azionari e la volatilità (Adrian, Boyarchenko e Giannone,
«Vulnerable Growth», AER 2019). Il cockpit di il PM (market-regime-cockpit) non ha uno storico del suo punteggio, quindi
qui se ne usa una versione ricostruibile; il nome dei segnali è lo stesso spirito, non lo stesso numero.

## L'idea
Regola `regime_macro` (nuova). Ritardo di pubblicazione FRED per frequenza (dal 13/12, secondo esame): NFCI e
STLFSI4 sono settimanali, si usano 7 giorni dopo la data della serie (prima 45).

```backtest
universo: [SPY, IEF, fred:NFCI, fred:STLFSI4]
regola: regime_macro
parametri: {rischio: SPY, rifugio: IEF}
prove:
  finestra: [126, 252]
  media: [0, 200]
  soglia: [0.5, 1.0]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino a SPY+IEF a pesi uguali o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,0% | 7,2% |
| Volatilità annua | 10,0% | 9,3% |
| Sharpe | 0,91 | 0,79 |
| Max drawdown | -20,2% | -24,8% |
| Trade | 103 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-06-13 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 8 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, IEF, fred:NFCI, fred:STLFSI4 (i simboli con ^ sono solo segnali); storia comune dal 2002-07-30. Esposizione lorda media 1,00, rotazione annua 10,10 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.

## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"rischio": "SPY", "rifugio": "IEF", "finestra": 252, "media": 0, "soglia": 1.0}`, Sharpe su tutta la storia 0,95.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da 0,50 a 0,95.
- Sottoperiodi (strategia / confronto): 2003-2011 1,18 / 0,71; 2011-2018 0,91 / 1,13; 2018-2026 0,75 / 0,88.
- Costi doppi: Sharpe fuori campione 0,90 (con i costi normali 0,89).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 87,84 pb per unità scambiata (la scheda ne usa 5 pb, margine 17,6 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 287 tentativi di tutto il desk: 0,92 (informativo: il verdetto usa i tentativi del file).
