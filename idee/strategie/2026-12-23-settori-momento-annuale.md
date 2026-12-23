# Settori USA per momento, una volta l'anno
Famiglia: strategia · 23/12/2026 · Claude (strategie algo) · Stato: da testare (nella zona viva della mappa dei costi, analisi/claude/2026-12-23-mappa-costi.md)

## In una riga
Ogni gennaio si tengono i 3 settori dell'S&P 500 più forti dell'ultimo anno, e per un anno non si tocca nulla.

## Cosa si dice online
- Il momento dei settori (Moskowitz e Grinblatt, Journal of Finance 1999) si ritrova su un secolo di dati
  ([arXiv 2412.14361](https://arxiv.org/html/2412.14361v1)).
- La versione mensile del desk (`2026-12-13-rotazione-settori`) è da rivedere: Sharpe 0,51 contro 0,66 dei pesi uguali.

## L'idea
È la stessa regola della versione mensile (rendimento da 12 mesi fa a un mese fa, primi 3, pesi uguali), con il
ribilancio una volta l'anno. Con 3 ETF UCITS di settore da 1.000 € ciascuno a Xetra, il costo è circa 0,52 punti
l'anno, nella zona viva della mappa. La versione mensile costa invece 6 punti. Si prova una sola variante, e il
desk ne conta circa 330 già provate.

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 252, primi: 3, finestra: 252}
direzione: long
costi_bps: 26
dal: 1999-01-01
```

## Cosa la smentirebbe
Due condizioni la bocciano, ciascuna da sola:
- dopo le tasse (0,63 punti l'anno di freno contro SPY tenuto) e i costi non batte SPY a pari rischio;
- l'information ratio contro SPY sta sotto la soglia del caso per circa 330 prove, cioè 2,91 / √anni (circa 0,6
  su 25 anni).

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: DA RIVEDERE** · supera le soglie del motore, ma non aggiunge al nucleo: dopo le tasse +0,2 punti contro il nucleo, drawdown -33,3% contro -31,2% (nucleo) e -20,9% (nucleo con più Treasury).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 12,1% | 11,0% |
| Volatilità annua | 19,6% | 18,0% |
| Sharpe | 0,68 | 0,67 |
| Max drawdown | -52,0% | -52,5% |
| Trade | 47 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2004-08-10 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 1 tentativi. Costi 26 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 11,0%, Sharpe 0,67, max drawdown -52,5%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, senza costo di finanziamento). Rendimento annuo 11,4%, Sharpe 0,69, max drawdown -52,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi medi fissi della strategia (Sharpe 0,69 contro 0,68).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse +0,2 punti contro il nucleo, drawdown -33,3% contro -31,2% (nucleo) e -20,9% (nucleo con più Treasury).

| 2004-08-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,1% | 7,2% | 8,3% |
| Drawdown (settimanale) | -31,2% | -20,9% | -33,3% |
| Mese peggiore | -8,7% | -7,6% | -9,6% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (i simboli con ^ sono solo segnali); storia comune dal 1999-01-04. Esposizione lorda media 1,00, rotazione annua 2,56 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2699 | 1554 | 1376 |
| Media netta per seduta (pb) | 4,98 | 4,73 | 6,60 |
| Sharpe strategia | 0,93 | 0,73 | 0,55 |
| Sharpe confronto | 0,86 | 0,99 | 0,46 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
