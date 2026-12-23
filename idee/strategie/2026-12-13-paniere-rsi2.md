# RSI a 2 giorni su un paniere di 5 indici
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (SOLIDA alla robustezza del 21/12; il motore la promuove, ma Sharpe 0,56 non migliora la RSI2 sul solo SPY, 0,59: il paniere non aggiunge)

## In una riga
La RSI2 su SPY, QQQ, DIA, IWM ed EFA insieme, con un quinto del capitale per indice: più segnali, meno tempo in
liquidità, rischio diviso.

## Cosa si dice online
La regola è positiva su tutti e cinque gli indici presi da soli (Sharpe 0,28-0,59, controlli del 13/12), ma investita
solo il 13-16% del tempo. Combinare segnali poco correlati nel tempo è il modo standard per alzare lo Sharpe di
strategie a bassa esposizione (es. Grinold e Kahn, legge fondamentale della gestione attiva).

## L'idea
Regola `paniere_rsi`: ogni indice usa la sua quota di 1/5 quando la sua RSI2 è sotto 10 sopra la media a 200, esce
sopra 70. Esecuzione alla chiusura (i portafogli non hanno ancora l'opzione apertura). Un tentativo.

```backtest
universo: [SPY, QQQ, DIA, IWM, EFA]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 5
dal: 2001-01-01
```

## Cosa la smentirebbe
Sharpe fuori campione non migliore della RSI2 sul solo SPY.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,3% | 10,2% |
| Volatilità annua | 6,3% | 20,0% |
| Sharpe | 0,56 | 0,58 |
| Max drawdown | -14,9% | -55,2% |
| Trade | 760 | 1 |
| Esposizione | 30,7% | 100,0% |

Periodo fuori campione 2006-09-21 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 1 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (14,6% investito, resto in liquidità a tasso zero). Rendimento annuo 1,7%, Sharpe 0,58, max drawdown -9,9%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY, QQQ, DIA, IWM, EFA (i simboli con ^ sono solo segnali); storia comune dal 2001-08-27. Esposizione lorda media 0,15, rotazione annua 15,21 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2413 | 1355 | 1325 |
| Media netta per seduta (pb) | 1,79 | 2,03 | -0,03 |
| Sharpe strategia | 0,69 | 0,70 | -0,02 |
| Sharpe confronto | 0,79 | 0,82 | 0,38 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"periodo": 2, "filtro": 200, "entrata": 10, "uscita": 70}`, Sharpe su tutta la storia 0,60.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,44 a 0,68.
- Sottoperiodi (strategia / confronto): 2002-2010 0,74 / 0,31; 2010-2018 0,50 / 0,92; 2018-2026 0,57 / 0,69.
- Costi doppi: Sharpe fuori campione 0,43 (con i costi normali 0,56).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 26,59 pb per unità scambiata (la scheda ne usa 5 pb, margine 5,3 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,90 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -11,7% l'anno dal 2006-09-22, con circa 75,1 ordini l'anno a 2,19 €. SPY tenuto fa 10,3%, SPY a pari rischio 5,7%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,23. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,64.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

