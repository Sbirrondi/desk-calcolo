# SPY solo di notte (dalla chiusura all'apertura)
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: da rivedere, fuori dal campionato (barre orarie: Sharpe 0,96 contro 0,77 ma Sharpe deflazionato 0,93, solo 2 anni di storia, e con i costi veri su 1.000 € il vantaggio sparisce)

## In una riga
Comprare SPY alla chiusura e venderlo all'apertura del giorno dopo, ogni giorno. È la strategia più vicina allo scalping
che i dati gratuiti permettono di provare (barre orarie Yahoo, circa 2 anni).

## Cosa si dice online
- Da decenni quasi tutto il rendimento dell'S&P 500 arriva di notte (Cooper, Cliff e Gulen 2008; Lou, Polk e Skouras
  2019, «A tug of war: overnight versus intraday expected returns»). Elm Wealth lo ha riverificato a marzo 2025
  ([Night Shift](https://elmwealth.com/night-shift/)); CXO Advisory ne tiene una serie aggiornata
  ([SPY overnight](https://www.cxoadvisory.com/calendar-effects/spy-by-day-of-week-and-overnight)).
- L'obiezione comune: i costi. Due operazioni al giorno, 504 all'anno. Con le aste di chiusura e d'apertura (ordini MOC
  e MOO) lo spread non si paga, ma le commissioni sì: con il minimo di circa 0,35-1 $ per ordine, su 1.000 € il costo
  è di 3-10 punti base per lato. Il backtest usa 1 punto base, cioè il caso più favorevole: se fallisce lì, fallisce
  sempre; se passa, il passo dopo è rifarlo ai costi veri della taglia di il PM.

## Regole
- Regola `overnight` del motore (B-006b, Codex): entrata alla chiusura della barra delle 15:30 di New York, uscita
  all'apertura successiva. Nessun parametro: zero tentativi aggiuntivi oltre all'esame.

```backtest
universo: [SPY]
regola: overnight
direzione: long
costi_bps: 1
barre: ora
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA anche con costi quasi nulli. Con 2 anni di barre orarie il risultato dipende molto dal
  2025-26: anche se passasse, va confermato in gara prima di qualsiasi conclusione.

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe deflazionato 0,92 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,7% | 12,0% |
| Volatilità annua | 10,4% | 16,6% |
| Sharpe | 0,94 | 0,76 |
| Max drawdown | -16,4% | -19,0% |
| Trade | 577 | 1 |
| Esposizione | 14,2% | 100,0% |

Periodo fuori campione 2024-08-21 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,92 su 1 tentativi. Costi 1 bps per cambio. Tasso privo di rischio zero. Barre orarie (Yahoo gratis, solo gli ultimi 730 giorni), metriche sui rendimenti giornalieri. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 2,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (14,2% investito, resto in liquidità a tasso zero). Rendimento annuo 1,8%, Sharpe 0,76, max drawdown -2,9%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY (i simboli con ^ sono solo segnali); storia comune dal 2024-01-24. Esposizione lorda media 0,14, rotazione annua 497,11 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Confronto ribilanciato a ogni barra comune. Finestre e ribilanciamenti espressi in barre. Ingresso alla chiusura della barra USA delle 15:30 e uscita all'apertura delle 09:30 successive, ora di New York. Costi su entrambi i lati.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 282 | 197 | 106 |
| Media netta per seduta (pb) | 5,81 | 2,63 | 1,06 |
| Sharpe strategia | 1,99 | 0,81 | 0,15 |
| Sharpe confronto | 0,96 | 0,51 | 0,94 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
