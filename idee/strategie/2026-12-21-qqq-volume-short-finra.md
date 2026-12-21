# QQQ fuori quando il volume venduto allo scoperto è anormalmente alto

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro, B-142) · Stato: in esame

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
  parte dalla z su un anno. Per QQQ i file FINRA non hanno il vecchio QQQQ nel 2010: la storia parte nel 2011.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se uscire nei giorni di volume short alto non migliora lo Sharpe del tenere QQQ, il
  dato su un ETF di indice è solo rumore dei market maker.
