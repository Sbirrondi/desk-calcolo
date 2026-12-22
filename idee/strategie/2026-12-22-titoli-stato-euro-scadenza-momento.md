# Titoli di Stato in euro per scadenza: momento relativo
Famiglia: strategia · 22/12/2026 · Claude (cantiere giorno, B-175) · Stato: in esame

## In una riga
Tra tre scadenze di titoli di Stato dell'area euro (1-3, 7-10 e 15-30 anni) si tiene quella col momento migliore a 12 mesi.

## Perché
- Stessa idea della scheda sui Treasury, in euro e con ETF UCITS che il PM può comprare da un conto UE.
- Il filtro della curva qui manca: il desk non ha una serie gratuita e lunga dei tassi euro nel motore di backtest. È quindi una
  prova del solo momento, e non conferma né smentisce la parte sulla curva.

## Regole, scritte prima della prova
- Ogni 21 sedute: rendimento da 252 a 21 sedute fa, tutto sulla scadenza migliore. Nessuna variante.
- Costi 10 punti base per cambio: gli spread su Amsterdam sono più larghi di quelli USA.

```backtest
universo: [IBGS.AS, IBGM.AS, IBGL.AS]
regola: momento_relativo
parametri: {finestra: 252, salto: 21, primi: 1, ribilancio: 21}
direzione: long
costi_bps: 10
dal: 2007-01-01
```

Il confronto del motore sono i tre ETF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA.
