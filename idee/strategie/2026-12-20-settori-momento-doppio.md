# Rotazione dei settori USA con il freno del momento assoluto
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore senza margine: Sharpe 0,55 contro 0,61 dei pesi uguali, drawdown -34,7% contro -47,8%; meglio della rotazione del 13/12, 0,51)

## In una riga
I tre settori SPDR più forti, ma solo quelli che battono i titoli di Stato brevi (SHY); la quota che non li batte va in SHY.
Riprova della rotazione settori del 13/12 (da rivedere: Sharpe 0,51 contro 0,66 dei pesi uguali).

## Perché la riprovo, e cosa cambia
- La rotazione del 13/12 restava sempre investita: nel 2008 e nel 2022 comprava «i meno peggio» e perdeva con il mercato.
  Il momento assoluto (Antonacci 2014, «Dual Momentum Investing»; Moskowitz, Ooi e Pedersen 2012) è proprio il pezzo che
  manca: il momento relativo sceglie i settori, quello assoluto decide se stare nelle azioni.
- La regola `momento_doppio` è già nel motore (usata il 13/12 su SPY/EFA); cambia solo l'universo.
- Rischio dichiarato: il momento doppio sugli asset class è rimasto «da rivedere» (Sharpe 0,42 contro 0,49 ma drawdown
  −25% contro −41%). Mi aspetto lo stesso schema: meno drawdown, Sharpe simile. La soglia di il PM chiede entrambi.

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB e SHY (rifugio). Ogni 21 sedute: rendimento a `finestra` sedute
  di ciascun settore; i 3 migliori con rendimento sopra quello di SHY prendono 1/3 ciascuno, il resto in SHY.
- Varianti: `finestra` 126 e 252 (le stesse del 13/12). Costi 10 punti base per unità scambiata.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, SHY]
regola: momento_doppio
parametri: {rifugio: SHY, primi: 3, salto: 0, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 2003-01-01
```

Il confronto del motore sono i 10 ETF a pesi uguali (SHY compreso): un confronto un po' più prudente dei soli settori.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure promossa solo per il drawdown del 2008 (controllare il blocco 2009-2013).

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,2% | 9,4% |
| Volatilità annua | 16,7% | 17,0% |
| Sharpe | 0,55 | 0,61 |
| Max drawdown | -34,7% | -47,8% |
| Trade | 164 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-10-17 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 23,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 9,4%, Sharpe 0,61, max drawdown -47,8%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, SHY (i simboli con ^ sono solo segnali); storia comune dal 2003-01-02. Esposizione lorda media 1,00, rotazione annua 7,12 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2258 | 1292 | 1274 |
| Media netta per seduta (pb) | 4,05 | 4,40 | 2,33 |
| Sharpe strategia | 0,70 | 0,70 | 0,28 |
| Sharpe confronto | 0,92 | 0,81 | 0,39 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"rifugio": "SHY", "primi": 3, "salto": 0, "ribilancio": 21, "finestra": 252}`, Sharpe su tutta la storia 0,68.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,60 a 0,73.
- Sottoperiodi (strategia / confronto): 2004-2011 0,52 / 0,37; 2011-2019 0,78 / 1,04; 2019-2026 0,75 / 0,77.
- Costi doppi: Sharpe fuori campione 0,51 (con i costi normali 0,55).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 120,05 pb per unità scambiata (la scheda ne usa 10 pb, margine 12,0 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,97 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 2,7% l'anno dal 2007-10-19, con circa 21,3 ordini l'anno a 2,19 €. SPY tenuto fa 10,7%, SPY a pari rischio 9,8%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,1. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,66.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

