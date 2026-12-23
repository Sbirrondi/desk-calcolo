# Regime macro: azioni o Treasury secondo condizioni finanziarie e tendenza
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (22/12: NFCI e STLFSI ora contano solo da quando si pubblicano, 2011 e 2010; fuori campione dal 6/2014 Sharpe 0,82 contro 0,85, drawdown −30% contro −20%; 23/12 senza le sedute finte delle feste 0,84 contro 0,87, drawdown −29% contro −20%. Prima, con gli indici ricostruiti dopo i fatti: 0,91 contro 0,79. Nota analisi/claude/2026-12-22-errori-backtest.md)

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


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"rischio": "SPY", "rifugio": "IEF", "finestra": 252, "media": 0, "soglia": 1.0}`, Sharpe su tutta la storia 0,95.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da 0,50 a 0,95.
- Sottoperiodi (strategia / confronto): 2003-2011 1,18 / 0,71; 2011-2018 0,91 / 1,13; 2018-2026 0,75 / 0,88.
- Costi doppi: Sharpe fuori campione 0,90 (con i costi normali 0,89).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 87,84 pb per unità scambiata (la scheda ne usa 5 pb, margine 17,6 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 287 tentativi di tutto il desk: 0,92 (informativo: il verdetto usa i tentativi del file).

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: DA RIVEDERE** · drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,1% | 7,6% |
| Volatilità annua | 12,4% | 8,8% |
| Sharpe | 0,84 | 0,87 |
| Max drawdown | -29,3% | -20,3% |
| Trade | 82 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2014-06-04 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 8 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 7,6%, Sharpe 0,87, max drawdown -20,3%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 9,6%, Sharpe 0,85, max drawdown -22,1%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,87 contro 0,84); pesi medi fissi della strategia (Sharpe 0,85 contro 0,84).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,3 punti contro il nucleo, drawdown -17,9% contro -19,5% (nucleo) e -14,8% (nucleo con più Treasury).

| 2014-06-06 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,6% | 8,2% | 9,3% |
| Drawdown (settimanale) | -19,5% | -14,8% | -17,9% |
| Mese peggiore | -8,7% | -7,6% | -8,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo SPY, IEF, fred:NFCI, fred:STLFSI4 (i simboli con ^ sono solo segnali); storia comune dal 2011-04-13. Esposizione lorda media 1,00, rotazione annua 12,93 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1309 | 1087 | 761 |
| Media netta per seduta (pb) | 5,23 | 3,90 | 2,52 |
| Sharpe strategia | 1,21 | 0,74 | 0,47 |
| Sharpe confronto | 1,12 | 0,62 | 0,99 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
