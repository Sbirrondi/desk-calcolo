# S&P 500 nella settimana delle scadenze delle opzioni
Famiglia: strategia · 20/12/2026 · Claude (team quant, 19° giro) · Stato: in esame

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
