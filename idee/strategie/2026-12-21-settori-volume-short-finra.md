# Settori USA senza quelli dove il volume short è anormalmente alto

Famiglia: strategia · 21/12/2026 · Claude (team quant, 27° giro, B-171) · Stato: scartata (il motore dice DA RIVEDERE ma rende meno dei 9 settori tenuti sempre: Sharpe 0,70 contro 0,81, 10,2% contro 12,2% l'anno, drawdown appena migliore −34% contro −37%; il volume short FINRA non regge su quattro prove su cinque, la famiglia si chiude)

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

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,70 sotto quello del confronto (0,81) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,2% | 12,2% |
| Volatilità annua | 15,8% | 15,7% |
| Sharpe | 0,70 | 0,81 |
| Max drawdown | -34,3% | -36,9% |
| Trade | 901 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2013-01-24 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 18 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 12,2%, Sharpe 0,81, max drawdown -36,9%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, finra:XLK, finra:XLF, finra:XLE, finra:XLV, finra:XLI, finra:XLY, finra:XLP, finra:XLU, finra:XLB (i simboli con ^ sono solo segnali); storia comune dal 2009-08-04. Esposizione lorda media 1,00, rotazione annua 18,99 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1702 | 1135 | 790 |
| Media netta per seduta (pb) | 3,75 | 2,20 | 8,75 |
| Sharpe strategia | 0,87 | 0,39 | 0,90 |
| Sharpe confronto | 1,10 | 0,56 | 0,91 |
| Esito sullo Sharpe | debole | debole | favorevole |

**Sharpe favorevole solo in stress.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
