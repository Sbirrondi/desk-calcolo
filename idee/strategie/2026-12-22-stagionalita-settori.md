# Stagionalità dei rendimenti sui settori USA
Famiglia: strategia · 22/12/2026 · Claude (team quant, 26° giro) · Stato: ipotesi scritta prima della prova

## In una riga
Ogni mese si compra il settore SPDR (o i due settori) che in passato ha reso di più proprio in quel mese
dell'anno; si tiene fino a fine mese.

## Cosa si dice online
- Heston e Sadka (2008, «Seasonality in the cross-section of stock returns», Journal of Financial Economics): il
  rendimento di un titolo in un mese predice il rendimento dello stesso mese negli anni seguenti, fino a 20 anni
  dopo, mentre gli altri mesi non lo predicono.
- Keloharju, Linnainmaa e Nyberg (2016, «Return Seasonalities», Journal of Finance): lo stesso effetto c'è tra
  settori, paesi, materie prime e anche tra i fattori; lo leggono come premi di rischio che cambiano nell'anno,
  non come errore di prezzo. È l'appiglio per usarlo su ETF di settore.
- Rischi noti: l'effetto sui panieri è più piccolo che sui titoli singoli; con 9 settori e una storia dal 1999 la
  media di ogni mese poggia su pochi anni (5 all'inizio, 26 alla fine), quindi è rumorosa.

## Perché questa e non un'altra
Il registro dei tentativi (365 prove al 21/12) ha già calendario fisso (inizio e fine mese, prefestivi, FOMC, BCE,
semestre invernale, fine anno), momento, bassa volatilità, vicinanza ai massimi e ritorno breve sui settori, ma
nessuna stagionalità **relativa** tra asset: qui il mese conta solo per scegliere quale settore tenere, non per
decidere se stare nel mercato.

## Ipotesi scritta prima della prova (22/12, prima di avere la regola nel motore)
- A fine mese, per ogni settore, media dei rendimenti dello stesso mese di calendario in tutti gli anni precedenti
  disponibili (minimo 5 anni). Si comprano i `primi` settori con la media più alta, a pesi uguali, dalla chiusura
  dell'ultimo giorno del mese alla chiusura dell'ultimo giorno del mese dopo.
- Due sole varianti, fissate ora e non ritoccate dopo: `primi` 1 e 2 (una o due gambe, adatte a 1.000 €).
- Costi 10 punti base per unità scambiata: IBKR Pro a scaglioni con 1.000 € su due gambe è circa 0,37 $ su 585 $,
  cioè 6,3 punti base, più 1-2 punti di spread su questi ETF. La robustezza raddoppia i costi a 20 punti base, che
  è il caso della tariffa fissa (1 $ minimo).
- Mi aspetto Sharpe intorno a quello dei 9 settori a pesi uguali e drawdown peggiore (uno o due settori sono più
  concentrati del paniere): con la soglia di il PM (Sharpe almeno quello del confronto meno 0,1 **e** drawdown
  migliore) la previsione onesta è BOCCIATA. Se passa, va guardato se il merito è di pochi mesi (per esempio
  energia in un periodo).

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (dal 1999; segnali dal 2004 per i 5 anni minimi).
- Regola `stagionalita` del motore (nuova): `primi`, `anni_min` 5, nessun tetto agli anni.
- Taglia per il PM: 1.000 €, una o due gambe; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: stagionalita
parametri: {anni_min: 5}
prove:
  primi: [1, 2]
direzione: long
costi_bps: 10
dal: 1999-01-01
```

Il confronto del motore sono i 9 settori a pesi uguali.

## Cosa la smentirebbe
- Sharpe fuori campione sotto 0,5 o sotto quello dei pesi uguali meno 0,1; drawdown peggiore del paniere.
- Un risultato che regge solo con `primi` 1 o solo in un sottoperiodo.

