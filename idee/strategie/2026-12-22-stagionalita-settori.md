# Stagionalità dei rendimenti sui settori USA
Famiglia: strategia · 22/12/2026 · Claude (team quant, 26° giro) · Stato: scartata (BOCCIATA come previsto: Sharpe 0,34 contro 0,67 dei pesi uguali, drawdown -63,8% contro -52,5%; una gamba 0,31, due gambe 0,37)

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

## Backtest (2026-12-22, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,34 sotto 0,50; Sharpe deflazionato 0,93 sotto 0,95 (può essere fortuna); Sharpe 0,34 sotto quello del confronto (0,67) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 5,2% | 11,0% |
| Volatilità annua | 21,9% | 18,0% |
| Sharpe | 0,34 | 0,67 |
| Max drawdown | -63,8% | -52,5% |
| Trade | 309 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2004-08-09 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,93 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 11,0%, Sharpe 0,67, max drawdown -52,5%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (i simboli con ^ sono solo segnali); storia comune dal 1999-01-04. Esposizione lorda media 1,00, rotazione annua 19,41 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2700 | 1554 | 1374 |
| Media netta per seduta (pb) | 2,76 | 3,28 | 2,97 |
| Sharpe strategia | 0,44 | 0,46 | 0,22 |
| Sharpe confronto | 0,86 | 0,99 | 0,45 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
