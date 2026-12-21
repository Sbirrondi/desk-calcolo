# Settori USA senza quelli dove il volume short è anormalmente alto

Famiglia: strategia · 21/12/2026 · Claude (team quant, 27° giro, B-171) · Stato: in esame

## In una riga
Si tengono a pesi uguali i 9 settori storici dell'S&P 500 tranne i 3 dove la quota di volume venduto allo scoperto,
riportata ogni sera dalla FINRA, è più alta rispetto alla loro storia dell'ultimo anno.

## Cosa si dice online
- Diether, Lee e Werner (RFS 2009): un volume short alto rispetto al solito prevede rendimenti più bassi nei giorni
  dopo. Wang, Yan e Zheng (JFE 2020): dopo la pubblicazione giornaliera dal 2009 l'effetto si riduce.
- Sul singolo ETF di indice il segnale ha retto solo su SPY (B-142, B-169: QQQ, IWM e DIA bocciate): qui si prova la
  versione in classifica tra settori, che non scommette sulla direzione del mercato.

## Regole
- Quota short = volume short / volume totale FINRA dell'ETF, media a 5 sedute, z sull'ultimo anno (252 sedute),
  valida dalla seduta dopo. Ogni settimana (5 sedute) si tolgono i 3 settori con la z più alta, gli altri 6 a pesi
  uguali. Parametri della scheda SPY (media 5, finestra 252), nessuna scelta sul campione.
- Varianti: `esclusi` 2 e 3. Costi 5 punti base.
- Taglia per il PM: 1.000 € sempre investiti; stop scritto −10% dal massimo (100 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, "finra:XLK", "finra:XLF", "finra:XLE", "finra:XLV", "finra:XLI", "finra:XLY", "finra:XLP", "finra:XLU", "finra:XLB"]
regola: quota_short_settori
parametri: {media: 5, finestra: 252, ribilancio: 5}
prove:
  esclusi: [2, 3]
direzione: long
costi_bps: 5
dal: 2009-08-01
```

Il confronto del motore sono i nove settori a pesi uguali sempre investiti.

## Avvisi sui dati
- Archivio FINRA del repo pubblico: somma delle sedi Nasdaq e NYSE fino al 2018, consolidato CNMS dopo; i salti tra
  fonti sono comuni a tutti i settori, quindi pesano meno in una classifica. Archivio dei 9 settori riempito il 21/12.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: togliere i settori più venduti allo scoperto non batte il tenerli tutti.
