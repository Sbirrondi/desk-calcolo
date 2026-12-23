# Covered call sistematica sullo S&P 500 quando il VIX è alto (indice CBOE BXM)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore ma senza margine: Sharpe 0,57 contro 0,56, drawdown -47% contro -48%)

## In una riga
Quando la volatilità implicita è cara (VIX sopra 20) si tiene la covered call mensile sull'S&P 500 (indice CBOE
BXM: compra l'indice e vende la call at-the-money a un mese); quando è a buon mercato si tiene l'S&P 500 pieno.

## Cosa si dice online
Il BXM ha avuto rendimenti vicini all'S&P 500 con circa due terzi della volatilità (Whaley 2002; Israelov e Nielsen
2015, «Covered calls uncovered»: il vantaggio viene dal premio di volatilità, il costo dal rialzo ceduto). Vendere la
call quando il premio è più ricco è la variante naturale.

## L'idea
Universo [SPY, ^BXM, ^VIX], con cboeidx:BXM (storico completo dal CSV pubblico CBOE; Yahoo non lo ha) negoziabile come proxy (indice CBOE senza costi di esecuzione delle opzioni:
dichiarato; su IBKR si replica con SPY o XSP e la vendita della call mensile). Regola `scambio_livello`, costi 5 pb sui
cambi. Confronto: metà SPY e metà BXM.

```backtest
universo: [SPY, "cboeidx:BXM", ^VIX]
negoziabili: ["cboeidx:BXM"]
regola: scambio_livello
parametri: {segnale: ^VIX, sopra: "cboeidx:BXM", sotto: SPY, media: 5}
prove:
  soglia: [18, 22]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al confronto o drawdown non migliore.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"segnale": "^VIX", "sopra": "cboeidx:BXM", "sotto": "SPY", "media": 5, "soglia": 22}`, Sharpe su tutta la storia 0,58.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da 0,53 a 0,58.
- Sottoperiodi (strategia / confronto): 2002-2010 0,24 / 0,20; 2010-2018 1,13 / 1,02; 2018-2026 0,53 / 0,67.
- Costi doppi: Sharpe fuori campione 0,55 (con i costi normali 0,58).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 81,11 pb per unità scambiata (la scheda ne usa 5 pb, margine 16,2 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 4,0% l'anno dal 2007-03-09, con circa 10,7 ordini l'anno a 2,19 €. SPY tenuto fa 10,3%, SPY a pari rischio 9,1%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,16. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,65.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,5% | 8,5% |
| Volatilità annua | 16,5% | 16,6% |
| Sharpe | 0,58 | 0,58 |
| Max drawdown | -46,6% | -47,5% |
| Trade | 107 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-03-06 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 24,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 8,5%, Sharpe 0,58, max drawdown -47,5%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 9,6%, Sharpe 0,60, max drawdown -51,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi medi fissi della strategia (Sharpe 0,60 contro 0,58).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,5 punti contro il nucleo, drawdown -33,6% contro -31,2% (nucleo) e -20,8% (nucleo con più Treasury).

| 2007-03-09 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,3% | 7,4% | 7,8% |
| Drawdown (settimanale) | -31,2% | -20,8% | -33,6% |
| Mese peggiore | -8,7% | -7,6% | -10,3% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo SPY, cboeidx:BXM, ^VIX (i simboli con ^ sono solo segnali); storia comune dal 2002-03-22. Esposizione lorda media 1,00, rotazione annua 10,71 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Indici usati come investibili (proxy di ricerca, non comprabili così): cboeidx:BXM. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2303 | 1355 | 1328 |
| Media netta per seduta (pb) | 4,33 | 5,07 | 1,53 |
| Sharpe strategia | 0,92 | 0,88 | 0,16 |
| Sharpe confronto | 0,91 | 0,88 | 0,28 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
