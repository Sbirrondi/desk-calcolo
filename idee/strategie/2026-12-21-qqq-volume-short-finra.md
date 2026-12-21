# QQQ fuori quando il volume venduto allo scoperto è anormalmente alto

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro, B-142) · Stato: scartata (il motore dice DA RIVEDERE: Sharpe 0,62 contro 0,92 di QQQ tenuto, 10,9% contro 18,4% l'anno, drawdown quasi uguale −34,4% contro −35,1%; non conferma SPY, niente campionato)

## In una riga
Si tiene QQQ, ma si esce quando la quota di volume venduto allo scoperto riportata ogni sera dalla FINRA è molto
sopra la sua media dell'ultimo anno: chi vende allo scoperto in quantità sa spesso qualcosa.

## Cosa si dice online
- Diether, Lee e Werner (Review of Financial Studies 2009, «Short-sale strategies and return predictability»): sui
  titoli USA un volume short alto prevede rendimenti più bassi nei giorni dopo.
- Wang, Yan e Zheng (Journal of Financial Economics 2020, «Shorting flows, public disclosure, and market
  efficiency»): dopo la pubblicazione giornaliera dei dati FINRA (dal 2009) la capacità di previsione si riduce ma
  non sparisce; il dato è pubblico e gratuito.
- Limite noto: il volume FINRA copre solo gli scambi fuori borsa e degli internalizzatori, e gran parte del volume
  short degli ETF è fatta dai market maker per fornire liquidità, non per scommettere al ribasso. Per questo serve
  la quota rispetto alla propria storia, non il livello.

## Regole
- Quota short = volume short / volume totale FINRA di QQQ (consolidato CNMS o somma delle sedi; QQQQ fino al 2011
  per il Nasdaq 100), media a 5 sedute, z sull'ultimo anno (252 sedute). Il file esce la sera: vale dalla seduta dopo.
- Variante A (`entrata` −1, `uscita` −1,5): sempre investiti, fuori quando z supera 1,5, si rientra sotto 1.
- Variante B (`entrata` 1, `uscita` 0): investiti solo quando la quota è anormalmente bassa (z sotto −1),
  fuori quando torna sopra la media.
- Costi 5 punti base. Taglia per il PM: 1.000 €; stop scritto −10% dal massimo (100 €).

```backtest
universo: [QQQ, "finra:QQQ"]
regola: segnale_soglia
parametri: {media: 5, finestra: 252, verso: -1}
prove:
  entrata: [-1.0, 1.0]
  uscita: [-1.5, 0.0]
direzione: long
costi_bps: 5
dal: 2009-08-01
```

Il confronto del motore è QQQ comprato e tenuto.

## Avvisi sui dati
- Archivio costruito il 21/12 nel repo pubblico: dal 2009 al 2018 somma delle sedi Nasdaq (FNSQ) e NYSE (FNYX), a
  volte con l'ADF (FNRA); dall'agosto 2018 il consolidato CNMS. I salti di livello tra fonti sono assorbiti solo in
  parte dalla z su un anno. Prima corsa del 21/12 senza il vecchio QQQQ (storia dal 2011, DA RIVEDERE 0,70 contro 0,87); archivio rifatto con QQQQ dal 2009 e seconda corsa.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se uscire nei giorni di volume short alto non migliora lo Sharpe del tenere QQQ, il
  dato su un ETF di indice è solo rumore dei market maker.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe deflazionato 0,93 sotto 0,95 (può essere fortuna); Sharpe 0,62 sotto quello del confronto (0,92) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,9% | 18,4% |
| Volatilità annua | 19,7% | 20,8% |
| Sharpe | 0,62 | 0,92 |
| Max drawdown | -34,4% | -35,1% |
| Trade | 49 | 1 |
| Esposizione | 76,4% | 100,0% |

Periodo fuori campione 2013-01-28 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,93 su 4 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 18 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (76,4% investito, resto in liquidità a tasso zero). Rendimento annuo 14,2%, Sharpe 0,92, max drawdown -27,6%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo QQQ, finra:QQQ (i simboli con ^ sono solo segnali); storia comune dal 2009-08-04. Esposizione lorda media 0,76, rotazione annua 6,74 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1700 | 1135 | 790 |
| Media netta per seduta (pb) | 4,05 | 3,43 | 8,67 |
| Sharpe strategia | 0,74 | 0,45 | 0,75 |
| Sharpe confronto | 1,17 | 0,63 | 1,02 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
