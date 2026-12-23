# Paniere RSI2 sui paesi europei

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro) · Stato: da rivedere (promossa dal motore: Sharpe 0,53 contro 0,36, drawdown -8,8% contro -62,1%, 921 trade; retrocessa il 21/12 perché fragile alla robustezza: con i costi doppi lo Sharpe fuori campione scende a 0,30; costo di pareggio 32 pb, sottoperiodi stabili 0,54/0,52/0,52; conferma il paniere USA sui mercati europei)

## In una riga
La regola del paniere RSI2 (in testa al banco di prova del 21/12) su un universo nuovo, con gli stessi parametri e
costi più alti: ETF USA su Germania, Francia, Italia, Spagna, Regno Unito, Svizzera e Olanda (dal 1996): verifica fuori dagli indici USA della regola in testa al banco di prova. Sono quotati a New York e seguono l'euro, quindi hanno anche il rischio di cambio.

## Cosa si dice online
- Connors e Alvarez («Short Term Trading Strategies That Work», 2008): RSI a 2 giorni sotto 10 sopra la media a 200
  giorni, uscita sopra 70. Sugli indici USA il desk l'ha promossa e trovata SOLIDA alla robustezza (21/12), ma lo
  Sharpe deflazionato con tutti i 307 tentativi del desk è 0,90, sotto 0,95: serve una conferma su mercati diversi.
- Parametri uguali alla scheda del 13/12 (periodo 2, filtro 200, entrata 10, uscita 70), senza ritocchi.

## Regole
- Ogni titolo ha 1/N del capitale e lo usa quando la sua RSI2 entra sotto 10 sopra la media a 200 giorni; esce
  sopra 70. Costi 10 punti base per cambio (spread più larghi degli ETF USA principali).

```backtest
universo: [EWG, EWQ, EWI, EWP, EWU, EWL, EWN]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 10
dal: 2001-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Se rende come sugli indici USA (Sharpe 0,56) il vantaggio non è un caso dell'S&P 500.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: FRAGILE** · con i costi doppi lo Sharpe fuori campione è 0,30

- Parametri della scelta finale: `{"periodo": 2, "filtro": 200, "entrata": 10, "uscita": 70}`, Sharpe su tutta la storia 0,53.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,33 a 0,54.
- Sottoperiodi (strategia / confronto): 2001-2010 0,54 / 0,43; 2010-2018 0,52 / 0,35; 2018-2026 0,52 / 0,53.
- Costi doppi: Sharpe fuori campione 0,30 (con i costi normali 0,53).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 31,82 pb per unità scambiata (la scheda ne usa 10 pb, margine 3,2 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 354 tentativi di tutto il desk: 0,92 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -14,9% l'anno dal 2006-03-17, con circa 88,7 ordini l'anno a 2,19 €. SPY tenuto fa 9,9%, SPY a pari rischio 5,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,23. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,64.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,8% | 5,9% |
| Volatilità annua | 5,6% | 23,2% |
| Sharpe | 0,53 | 0,36 |
| Max drawdown | -8,8% | -62,1% |
| Trade | 921 | 1 |
| Esposizione | 31,5% | 100,0% |

Periodo fuori campione 2006-03-16 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 1 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (12,4% investito, resto in liquidità a tasso zero). Rendimento annuo 1,0%, Sharpe 0,36, max drawdown -10,1%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (12,4% investito, resto in liquidità a tasso zero). Rendimento annuo 1,0%, Sharpe 0,36, max drawdown -10,1%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,2 punti contro il nucleo, drawdown -25,2% contro -31,2% (nucleo) e -20,8% (nucleo con più Treasury).

| 2006-03-17 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 7,9% | 7,0% | 6,7% |
| Drawdown (settimanale) | -31,2% | -20,8% | -25,2% |
| Mese peggiore | -8,7% | -7,6% | -8,7% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo EWG, EWQ, EWI, EWP, EWU, EWL, EWN (i simboli con ^ sono solo segnali); storia comune dal 2001-01-02. Esposizione lorda media 0,12, rotazione annua 12,86 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2457 | 1393 | 1376 |
| Media netta per seduta (pb) | 1,37 | 1,43 | 0,57 |
| Sharpe strategia | 0,54 | 0,72 | 0,31 |
| Sharpe confronto | 0,35 | 0,65 | 0,23 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
