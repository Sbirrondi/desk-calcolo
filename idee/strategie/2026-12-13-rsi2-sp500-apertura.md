# RSI a 2 giorni sullo S&P 500, eseguita all'apertura dopo il segnale
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: fuori gara dal 21/12 (doppione di «rsi2 sp500 (alla chiusura)», correlazione 0,94 tra le curve: in campionato resta la migliore della famiglia). Prima: promossa (Sharpe 0,52 contro 0,55, drawdown -16% contro -55%; debole nel blocco 2014-2020, Sharpe 0,18) → campionato insieme alla versione in chiusura

## In una riga
La stessa regola promossa sullo S&P 500, ma con l'ordine eseguito all'apertura della seduta dopo il segnale invece che
alla chiusura: è come la farebbe il PM senza un ordine «a fine seduta» (MOC).

## Cosa si dice online
Il thread di ricerca del desk l'ha provata su VOO dal 2011 con prezzi Fiscal.ai: all'apertura rende 1,9% annuo e
Sharpe 0,57 contro 0,73 del compra e tieni. Se il vantaggio sta tutto nella notte tra il segnale e l'apertura, la
strategia esiste solo con ordini in chiusura (MOC o LOC, che IBKR offre).

## L'idea
Vedi [la versione in chiusura](2026-12-13-rsi2-sp500.md). Stessi parametri, un solo tentativo.

```backtest
ticker: SPY
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 5
esecuzione: apertura
dal: 1995-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,3: allora la RSI2 si fa solo con ordini in chiusura.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"periodo": 2, "filtro": 200, "entrata": 10, "uscita": 70}`, Sharpe su tutta la storia 0,69.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,51 a 0,76.
- Sottoperiodi (strategia / confronto): 1995-2006 1,01 / 0,58; 2006-2016 0,57 / 0,45; 2016-2026 0,46 / 0,83.
- Costi doppi: Sharpe fuori campione 0,41 (con i costi normali 0,52).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 27,08 pb per unità scambiata (la scheda ne usa 5 pb, margine 5,4 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 287 tentativi di tutto il desk: 0,89 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -0,7% l'anno dal 2003-12-05, con circa 16,1 ordini l'anno a 2,19 €. SPY tenuto fa 10,0%, SPY a pari rischio 5,9%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,26. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,6.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 3,3% | 9,0% |
| Volatilità annua | 6,6% | 19,0% |
| Sharpe | 0,52 | 0,55 |
| Max drawdown | -15,6% | -55,2% |
| Trade | 185 | 1 |
| Esposizione | 13,4% | 100,0% |

Periodo fuori campione 2001-05-17 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 1 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione all'apertura della seduta dopo il segnale. Storia 31,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Compra e tieni a pari esposizione (13,4% investito, resto in liquidità a tasso zero). Rendimento annuo 1,4%, Sharpe 0,55, max drawdown -9,1%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: compra e tieni a pari esposizione (Sharpe 0,55 contro 0,52).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,2 punti contro il nucleo, drawdown -25,2% contro -31,2% (nucleo) e -21,0% (nucleo con più Treasury).

| 2003-12-05 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 7,9% | 7,0% | 6,7% |
| Drawdown (settimanale) | -31,2% | -21,0% | -25,2% |
| Mese peggiore | -8,7% | -7,6% | -8,7% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 3023 | 1771 | 1644 |
| Media netta per seduta (pb) | 1,43 | 1,96 | 0,57 |
| Sharpe strategia | 0,53 | 0,63 | 0,33 |
| Sharpe confronto | 0,90 | 0,53 | 0,39 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
