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

