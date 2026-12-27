# SPY fuori quando il volume venduto allo scoperto è anormalmente alto

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro, B-142) · Stato: PROMOSSA → paper trading (23/12, dopo il controllo indipendente B-176 e la correzione delle sedute finte nelle feste: Sharpe 0,79 contro 0,86 di SPY tenuto, drawdown −21,5% contro −33,7%, esposta il 72%; regola di promozione fissata il 13/12, uguale per tutte: Sharpe almeno pari al confronto meno 0,10 (0,79 ≥ 0,76) E drawdown migliore (−21,5% contro −33,7%); il regime macro passa sullo Sharpe ma cade sul drawdown, −29% contro −20%; prima 0,81 contro 0,85, drawdown −21,5% contro −33,7%, esposta il 72%; rende meno, 10,2% contro 13,5% l'anno: è una riduzione del rischio, non più rendimento; UN SOLO MERCATO: non la confermano QQQ 0,62 contro 0,92, IWM 0,47 contro 0,52, DIA 0,56 contro 0,75 (B-169); robustezza SOLIDA il 21/12: vicini 0,76-0,96, costi doppi 0,79, ma 2021-26 pari a SPY, 0,72 contro 0,74)

## In una riga
Si tiene SPY, ma si esce quando la quota di volume venduto allo scoperto riportata ogni sera dalla FINRA è molto
sopra la sua media dell'ultimo anno: chi vende allo scoperto in quantità sa spesso qualcosa.

## Cosa si dice online
- Diether, Lee e Werner (Review of Financial Studies 2009, «Short-sale strategies and return predictability»): sui
  titoli USA un volume short alto prevede rendimenti più bassi nei giorni dopo.
- Wang, Yan e Zheng (Journal of Financial Economics 2020, «Shorting flows, public disclosure, and market
  efficiency»): dopo la pubblicazione giornaliera dei dati FINRA (dal 2009) la capacità di previsione si riduce ma
  non sparisce; il dato è pubblico e gratuito.
- Limite noto: il volume FINRA copre solo gli scambi fuori borsa e degli internalizzatori, e gran parte del volume
  short degli ETF è fatta dai market maker per fornire liquidità, non per scommettere al ribasso. Per questo serve
  la quota rispetto alla propria storia, non il livello.

## Regole
- Quota short = volume short / volume totale FINRA di SPY (consolidato CNMS o somma delle sedi),
  media a 5 sedute, z sull'ultimo anno (252 sedute). Il file esce la sera: vale dalla seduta dopo.
- Variante A (`entrata` −1, `uscita` −1,5): sempre investiti, fuori quando z supera 1,5, si rientra sotto 1.
- Variante B (`entrata` 1, `uscita` 0): investiti solo quando la quota è anormalmente bassa (z sotto −1),
  fuori quando torna sopra la media.
- Costi 5 punti base. Taglia per il PM: 1.000 €; stop scritto −10% dal massimo (100 €).

```backtest
universo: [SPY, "finra:SPY"]
regola: segnale_soglia
parametri: {media: 5, finestra: 252, verso: -1}
prove:
  entrata: [-1.0, 1.0]
  uscita: [-1.5, 0.0]
direzione: long
costi_bps: 5
dal: 2009-08-01
```

Il confronto del motore è SPY comprato e tenuto.

## Avvisi sui dati
- Archivio costruito il 21/12 nel repo pubblico: dal 2009 al 2018 somma delle sedi Nasdaq (FNSQ) e NYSE (FNYX), a
  volte con l'ADF (FNRA); dall'agosto 2018 il consolidato CNMS. I salti di livello tra fonti sono assorbiti solo in
  parte dalla z su un anno.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se uscire nei giorni di volume short alto non migliora lo Sharpe del tenere SPY, il
  dato su un ETF di indice è solo rumore dei market maker.



## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 7,2% l'anno dal 2013-01-25, con circa 6,6 ordini l'anno a 2,19 €. SPY tenuto fa 13,6%, SPY a pari rischio 11,5%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,17. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,78.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,0% | 14,1% |
| Volatilità annua | 13,1% | 16,9% |
| Sharpe | 0,80 | 0,86 |
| Max drawdown | -21,5% | -33,7% |
| Trade | 46 | 1 |
| Esposizione | 72,3% | 100,0% |

Periodo fuori campione 2013-01-24 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 4 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 17,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (72,3% investito, resto in liquidità a tasso zero). Rendimento annuo 10,3%, Sharpe 0,86, max drawdown -25,3%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (72,3% investito, resto in liquidità a tasso zero). Rendimento annuo 10,3%, Sharpe 0,86, max drawdown -25,3%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,86 contro 0,80); pesi medi fissi della strategia (Sharpe 0,86 contro 0,80).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,3 punti contro il nucleo, drawdown -17,9% contro -19,5% (nucleo) e -14,8% (nucleo con più Treasury).

| 2013-01-25 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,9% | 8,3% | 9,6% |
| Drawdown (settimanale) | -19,5% | -14,8% | -17,9% |
| Mese peggiore | -8,7% | -7,6% | -7,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo SPY, finra:SPY (i simboli con ^ sono solo segnali); storia comune dal 2009-08-04. Esposizione lorda media 0,72, rotazione annua 6,48 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1637 | 1101 | 762 |
| Media netta per seduta (pb) | 4,69 | 1,20 | 7,22 |
| Sharpe strategia | 1,09 | 0,23 | 1,09 |
| Sharpe confronto | 1,18 | 0,57 | 0,96 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"media": 5, "finestra": 252, "verso": -1, "entrata": -1.0, "uscita": -1.5}`, Sharpe su tutta la storia 0,97.
- Parametri vicini (±25% gli interi, ±10% i decimali, 10 prove): Sharpe da 0,76 a 0,99.
- Sottoperiodi (strategia / confronto): 2010-2015 1,08 / 0,89; 2015-2021 1,10 / 0,94; 2021-2026 0,78 / 0,76.
- Costi doppi: Sharpe fuori campione 0,78 (con i costi normali 0,80).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 152,63 pb per unità scambiata (la scheda ne usa 5 pb, margine 30,5 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 0,98 (informativo: il verdetto usa i tentativi del file).
