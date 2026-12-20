# S&P 500 a volatilità gestita
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: da rivedere (Sharpe 0,71 contro 0,63 di SPY, drawdown -28,1% contro -55,2%, ma il motore conta 1 solo trade perché resta sempre investita: la soglia dei 30 trade non è fatta per questo tipo di strategia; decide la robustezza)

## In una riga
Sempre investiti in SPY, ma con un'esposizione che scala verso una volatilità annua del 12%: meno azioni quando il
mercato è agitato, fino a 1,5 volte quando è calmo.

## Cosa si dice online
- Moreira e Muir (2017, «Volatility-Managed Portfolios», Journal of Finance): scalare l'esposizione con l'inverso
  della varianza recente alza lo Sharpe del mercato, perché la volatilità alta non è pagata con rendimenti più alti
  nel breve.
- Critiche: Cederburg, O'Doherty, Wang e Yan (2020) trovano che fuori campione il guadagno è piccolo e instabile;
  con leva e costi può sparire. Per questo la leva massima è 1,5 e i costi sono quelli pieni.

## Regole
- Universo: SPY. Peso base 100%, scalato ogni giorno da volatilità obiettivo / volatilità realizzata (motore,
  `vol_obiettivo`), con leva massima 1,5 e il dato del giorno prima.
- Nessuna griglia di parametri: un solo tentativo, dichiarato prima.
- Taglia per il PM: 1.000 € in SPY, con la leva fino a 1.500 € di esposizione sul conto a margine; stop scritto −20%.

```backtest
universo: [SPY]
regola: pesi_uguali
direzione: long
costi_bps: 5
vol_obiettivo: 0.12
leva_max: 1.5
dal: 2000-01-01
```

Il confronto del motore è SPY comprato e tenuto.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, oppure costo di pareggio sotto 10 punti base alla robustezza (la gestione della
  volatilità scambia spesso).

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: DA RIVEDERE** · solo 1 trade fuori campione (minimo 30).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,7% | 10,8% |
| Volatilità annua | 12,9% | 19,0% |
| Sharpe | 0,71 | 0,63 |
| Max drawdown | -28,1% | -55,2% |
| Trade | 1 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2005-05-26 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 1 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (89,9% investito, resto in liquidità a tasso zero). Rendimento annuo 9,8%, Sharpe 0,63, max drawdown -51,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,90, rotazione annua 2,90 volte il capitale, volatilità obiettivo 12,0% con leva massima 1,50. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2590 | 1462 | 1374 |
| Media netta per seduta (pb) | 4,10 | 4,30 | 2,10 |
| Sharpe strategia | 0,81 | 0,86 | 0,39 |
| Sharpe confronto | 0,91 | 0,85 | 0,41 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
