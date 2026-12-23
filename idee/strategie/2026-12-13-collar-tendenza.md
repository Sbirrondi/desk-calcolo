# Collar sistematico sotto la media a 200 giorni (indice CBOE CLL)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore ma senza margine: Sharpe 0,83 contro 0,88, drawdown -22% contro -24%)

## In una riga
S&P 500 pieno quando è sopra la sua media a 200 giorni; sotto la media si passa al collar (indice CBOE CLL: indice più
put 5% fuori dal denaro a 3 mesi, finanziata con la call 10% fuori a un mese).

## Cosa si dice online
Il collar riduce molto il drawdown al prezzo di parte del rialzo (Szado e Schneeweis 2010 sui collar su QQQ e
indici); applicarlo solo nelle fasi di tendenza negativa lascia correre i rialzi.

## L'idea
Universo [SPY, ^CLL], con cboeidx:CLL (storico completo dal CSV pubblico CBOE; Yahoo non lo ha) negoziabile come proxy (senza costi delle opzioni: dichiarato). Regola
`regime_macro` con la sola media di prezzo. Costi 5 pb.

```backtest
universo: [SPY, "cboeidx:CLL"]
negoziabili: ["cboeidx:CLL"]
regola: regime_macro
parametri: {rischio: SPY, rifugio: "cboeidx:CLL", soglia: 1.0}
prove:
  media: [150, 200]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al confronto o drawdown non migliore.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"rischio": "SPY", "rifugio": "cboeidx:CLL", "soglia": 1.0, "media": 150}`, Sharpe su tutta la storia 0,85.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da 0,69 a 0,85.
- Sottoperiodi (strategia / confronto): 2009-2015 1,06 / 0,97; 2015-2021 0,67 / 0,84; 2021-2026 0,84 / 0,78.
- Costi doppi: Sharpe fuori campione 0,78 (con i costi normali 0,83).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 79,07 pb per unità scambiata (la scheda ne usa 5 pb, margine 15,8 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 6,0% l'anno dal 2012-04-27, con circa 13,9 ordini l'anno a 2,19 €. SPY tenuto fa 13,4%, SPY a pari rischio 11,5%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,16. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,76.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,8% | 11,9% |
| Volatilità annua | 13,5% | 13,5% |
| Sharpe | 0,83 | 0,90 |
| Max drawdown | -22,0% | -24,4% |
| Trade | 102 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2012-04-23 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 18,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 11,9%, Sharpe 0,90, max drawdown -24,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 13,4%, Sharpe 0,88, max drawdown -30,8%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,90 contro 0,83); pesi medi fissi della strategia (Sharpe 0,88 contro 0,83).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,2 punti contro il nucleo, drawdown -19,3% contro -19,5% (nucleo) e -14,8% (nucleo con più Treasury).

| 2012-04-27 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,8% | 8,2% | 9,5% |
| Drawdown (settimanale) | -19,5% | -14,8% | -19,3% |
| Mese peggiore | -8,7% | -7,6% | -8,5% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo SPY, cboeidx:CLL (i simboli con ^ sono solo segnali); storia comune dal 2008-08-26. Esposizione lorda media 1,00, rotazione annua 13,80 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Indici usati come investibili (proxy di ricerca, non comprabili così): cboeidx:CLL. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1754 | 1157 | 777 |
| Media netta per seduta (pb) | 4,62 | 3,09 | 6,03 |
| Sharpe strategia | 1,00 | 0,51 | 1,05 |
| Sharpe confronto | 1,01 | 0,66 | 1,09 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
