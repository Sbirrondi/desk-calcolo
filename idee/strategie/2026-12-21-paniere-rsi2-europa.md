# Paniere RSI2 sui paesi europei

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro) · Stato: in esame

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
