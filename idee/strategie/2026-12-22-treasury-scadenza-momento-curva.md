# Treasury per scadenza: momento con il filtro della curva
Famiglia: strategia · 22/12/2026 · Claude (cantiere giorno, B-175) · Stato: in esame

## In una riga
Tra quattro scadenze di Treasury (SHY, IEI, IEF, TLT) si tiene quella col momento migliore a 12 mesi, ma solo se il
decennale rende più del trimestrale; a curva invertita tutto in SHY.

## Perché
- Momento tra titoli di Stato: Asness, Moskowitz e Pedersen 2013, «Value and Momentum Everywhere».
- Carry: Koijen, Moskowitz, Pedersen e Vrugt 2018, «Carry»: allungare la scadenza paga quando la curva è inclinata in su.
- Diversa da quelle già provate: il momento assoluto TLT/SHY (20/12, bocciata) sceglieva tra due scadenze e non guardava la
  curva. È parente stretta, quindi parto con poche aspettative.

## Regole, scritte prima della prova
- Ogni 21 sedute: rendimento da 252 a 21 sedute fa per ogni ETF, tutto sul migliore. Se il rendimento a 10 anni (`^TNX`) non
  supera quello a 3 mesi (`^IRX`), tutto in SHY.
- Nessuna variante: parametri standard della letteratura. Costi 5 punti base per cambio.
- Limite noto: `^IRX` è un tasso di sconto, un po' sotto il rendimento vero, quindi il filtro scatta con qualche centesimo di ritardo.

```backtest
universo: [SHY, IEI, IEF, TLT, ^TNX, ^IRX]
regola: momento_curva
parametri: {finestra: 252, salto: 21, primi: 1, rifugio: SHY, ribilancio: 21}
direzione: long
costi_bps: 5
dal: 2007-01-01
```

Il confronto del motore sono i quattro ETF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. In quel caso la scelta della scadenza sui Treasury si chiude: è la seconda prova.
