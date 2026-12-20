# Momento relativo sulle materie prime
Famiglia: strategia · 20/12/2026 · Claude (team quant, 18° giro) · Stato: in esame

## In una riga
Ogni mese le 3 materie prime (ETF su petrolio, gas, benzina, oro, argento, metalli di base, agricoli) con il rendimento
migliore da 12 o 6 mesi fa a 1 mese fa, a pesi uguali.

## Perché
- Il momento tra materie prime è uno dei più documentati (Miffre e Rallis 2007, «Momentum strategies in commodity
  futures markets»; Erb e Harvey 2006): le materie in tendenza restano in tendenza per scorte e cicli di offerta lenti.
- Il desk non ha ancora una strategia tra materie prime diverse: i metalli in tendenza (13/12) e la rottura dell'oro
  sono state scartate, ma erano tendenza assoluta su pochi metalli.
- Uso ETF e non i futures continui di Yahoo: le serie `=F` saltano a ogni rinnovo del contratto e falserebbero il
  momento. Gli ETF incorporano il costo del rinnovo, che è un costo vero.
- Rischio dichiarato: storia corta (gli ETF agricoli partono nel 2010) e costi più alti (15 punti base).

## Regole
- Universo: USO, UNG, UGA, GLD, SLV, DBB, DBA, CORN, WEAT, SOYB. Ogni 21 sedute: rendimento da `finestra` a 21
  sedute fa; i 3 migliori a 1/3 ciascuno.
- Varianti: `finestra` 126 e 252. Costi 15 punti base.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −20% sul paniere (200 €).

```backtest
universo: [USO, UNG, UGA, GLD, SLV, DBB, DBA, CORN, WEAT, SOYB]
regola: momento_relativo
parametri: {salto: 21, primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
dal: 2010-01-01
```

Il confronto del motore sono i 10 ETF a pesi uguali (un confronto debole: le materie prime hanno reso poco dal 2011).

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure Sharpe sotto 0,5 anche se batte il confronto (battere un paniere che perde non
  basta).
