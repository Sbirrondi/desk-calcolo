# S&P 500 a volatilità gestita
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: in esame

## In una riga
Sempre investiti in SPY, ma con un'esposizione che scala verso una volatilità annua del 12%: meno azioni quando il
mercato è agitato, fino a 1,5 volte quando è calmo.

## Cosa si dice online
- Moreira e Muir (2017, «Volatility-Managed Portfolios», Journal of Finance): scalare l'esposizione con l'inverso
  della varianza recente alza lo Sharpe del mercato, perché la volatilità alta non è pagata con rendimenti più alti
  nel breve.
- Critiche: Cederburg, O'Doherty, Wang e Yan (2020) trovano che fuori campione il guadagno è piccolo e instabile;
  con leva e costi può sparire. Per questo la leva massima è 1,5 e i costi sono quelli pieni.

## Regole
- Universo: SPY. Peso base 100%, scalato ogni giorno da volatilità obiettivo / volatilità realizzata (motore,
  `vol_obiettivo`), con leva massima 1,5 e il dato del giorno prima.
- Nessuna griglia di parametri: un solo tentativo, dichiarato prima.
- Taglia per il PM: 1.000 € in SPY, con la leva fino a 1.500 € di esposizione sul conto a margine; stop scritto −20%.

```backtest
universo: [SPY]
regola: pesi_uguali
direzione: long
costi_bps: 5
vol_obiettivo: 0.12
leva_max: 1.5
dal: 2000-01-01
```

Il confronto del motore è SPY comprato e tenuto.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, oppure costo di pareggio sotto 10 punti base alla robustezza (la gestione della
  volatilità scambia spesso).
