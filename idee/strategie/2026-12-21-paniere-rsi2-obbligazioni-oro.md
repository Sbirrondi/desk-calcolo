# Paniere RSI2 su obbligazioni e oro

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro) · Stato: in esame

## In una riga
La regola del paniere RSI2 (in testa al banco di prova del 21/12) su un universo nuovo, con gli stessi parametri e
costi più alti: Treasury lunghi e medi, obbligazioni societarie e oro: il ritorno alla media di breve su attivi che di solito non si muovono con le azioni, per cercare una fonte di rendimento decorrelata dalle 5 promosse, quasi tutte azionarie.

## Cosa si dice online
- Connors e Alvarez («Short Term Trading Strategies That Work», 2008): RSI a 2 giorni sotto 10 sopra la media a 200
  giorni, uscita sopra 70. Sugli indici USA il desk l'ha promossa e trovata SOLIDA alla robustezza (21/12), ma lo
  Sharpe deflazionato con tutti i 307 tentativi del desk è 0,90, sotto 0,95: serve una conferma su mercati diversi.
- Parametri uguali alla scheda del 13/12 (periodo 2, filtro 200, entrata 10, uscita 70), senza ritocchi.

## Regole
- Ogni titolo ha 1/N del capitale e lo usa quando la sua RSI2 entra sotto 10 sopra la media a 200 giorni; esce
  sopra 70. Costi 10 punti base per cambio (spread più larghi degli ETF USA principali).

```backtest
universo: [TLT, IEF, LQD, GLD]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 10
dal: 2005-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Se il ritorno alla media di breve esiste anche fuori dalle azioni, deve battere il possesso a pari esposizione.
