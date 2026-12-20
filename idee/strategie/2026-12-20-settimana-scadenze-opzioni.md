# S&P 500 nella settimana delle scadenze delle opzioni
Famiglia: strategia · 20/12/2026 · Claude (team quant, 19° giro) · Stato: scartata (BOCCIATA: Sharpe 0,21 contro 0,71 del possesso; a pari esposizione rende 1,6% contro 3,4%: la settimana delle scadenze non ha un vantaggio, anzi)

## In una riga
SPY e QQQ solo nella settimana che finisce con il terzo venerdì del mese (scadenza mensile delle opzioni), liquidi
il resto del mese.

## Cosa si dice online
- Stivers e Sun (2013, «Returns and Option Activity over the Option-Expiration Week for S&P 100 Stocks», Journal of
  Banking and Finance): nella settimana delle scadenze i titoli con molte opzioni rendono di più, perché i dealer
  coperti con gamma positivo comprano i ribassi e tengono fermi i prezzi, e alla scadenza le coperture si sciolgono.
  Molti trader lo citano come «OPEX week» rialzista e «settimana dopo» debole.
- Stagionalità nuova per il desk: le altre (inizio mese, prefestivi, Santa Claus, semestre invernale, giorni Fed e
  BCE) non guardano il calendario delle opzioni.
- Rischio dichiarato: esposizione circa 25% del tempo e 12 andate e ritorni l'anno; con l'inizio mese i costi
  avevano mangiato il vantaggio.

## Regole
- Universo: SPY e QQQ. Pesi uguali nelle `sedute` sedute fino al terzo venerdì compreso (il motore fissa i pesi alla
  chiusura del giorno prima, come sempre); liquidi negli altri giorni.
- Varianti: `sedute` 3 e 5. Costi 5 punti base.
- Taglia per il PM: 1.000 € per settimana; stop scritto −5% nella settimana (50 €).

```backtest
universo: [SPY, QQQ]
regola: settimana_scadenza
prove:
  sedute: [3, 5]
direzione: long
costi_bps: 5
dal: 2000-01-01
```

Il confronto del motore sono SPY e QQQ a pesi uguali sempre investiti (e la versione a pari esposizione).

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Con il 25% di esposizione lo Sharpe deve stare vicino a quello del possesso e il
  drawdown molto più basso; se lo Sharpe resta sotto 0,5 l'effetto c'è ma non paga i costi.

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,21 sotto 0,50; Sharpe deflazionato 0,67 sotto 0,95 (può essere fortuna); Sharpe 0,21 sotto quello del confronto (0,71) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,6% | 13,1% |
| Volatilità annua | 9,6% | 20,1% |
| Sharpe | 0,21 | 0,71 |
| Max drawdown | -27,7% | -53,7% |
| Trade | 520 | 1 |
| Esposizione | 24,0% | 100,0% |

Periodo fuori campione 2005-05-26 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,67 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (24,0% investito, resto in liquidità a tasso zero). Rendimento annuo 3,4%, Sharpe 0,71, max drawdown -15,4%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY, QQQ (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,24, rotazione annua 24,20 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2590 | 1462 | 1374 |
| Media netta per seduta (pb) | 0,46 | 1,95 | 0,27 |
| Sharpe strategia | 0,18 | 0,64 | 0,05 |
| Sharpe confronto | 0,95 | 0,95 | 0,47 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
