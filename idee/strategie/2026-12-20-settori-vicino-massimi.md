# Settori USA vicini ai massimi di 52 settimane
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: in esame

## In una riga
Ogni mese i 3 settori SPDR con la chiusura più vicina al loro massimo degli ultimi 6 o 12 mesi, a pesi uguali.

## Cosa si dice online
- George e Hwang (2004, «The 52-Week High and Momentum Investing», Journal of Finance): la vicinanza al massimo a
  52 settimane spiega gran parte del momento e non si inverte nel lungo periodo. L'idea è l'ancoraggio: gli
  investitori esitano a comprare vicino al massimo, e il prezzo ci arriva in ritardo.
- È diversa dalla rotazione del 13/12 (rendimento a 6-12 mesi, da rivedere): qui conta dove sta il prezzo rispetto al
  massimo, non quanto è salito.

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB. Ogni 21 sedute: chiusura diviso massimo delle ultime
  `finestra` sedute; i 3 rapporti più alti prendono 1/3 ciascuno.
- Varianti: `finestra` 126 e 252. Costi 10 punti base per unità scambiata.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: vicino_massimi
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 2000-01-01
```

Il confronto del motore sono i 9 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure Sharpe sotto quello della rotazione per rendimento del 13/12 (0,51): in quel
  caso la vicinanza ai massimi non aggiunge niente al momento semplice.
