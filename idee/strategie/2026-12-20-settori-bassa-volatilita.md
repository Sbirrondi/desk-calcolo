# Settori USA a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: in esame

## In una riga
Ogni mese i 3 settori SPDR con la volatilità più bassa degli ultimi 3 o 6 mesi, a pesi uguali.

## Cosa si dice online
- L'anomalia della bassa volatilità: i titoli meno volatili hanno reso quanto o più dei volatili con meno rischio
  (Baker, Bradley e Wurgler 2011, «Benchmarks as Limits to Arbitrage»; Frazzini e Pedersen 2014, «Betting Against
  Beta»). Sui settori l'effetto è più debole che sui titoli singoli, ma è la versione che si compra con 3 ETF.
- Rischio noto: la bassa volatilità è anche una scommessa sui tassi (utility e consumi di base soffrono quando i
  tassi salgono, come nel 2022).

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB. Ogni 21 sedute: deviazione standard dei rendimenti
  giornalieri sulle ultime `finestra` sedute; i 3 più bassi prendono 1/3 ciascuno.
- Varianti: `finestra` 63 e 126. Costi 10 punti base per unità scambiata.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 10
dal: 2000-01-01
```

Il confronto del motore sono i 9 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Mi aspetto drawdown migliore e Sharpe simile: la soglia di il PM chiede entrambi
  (Sharpe almeno quello del confronto meno 0,1 e drawdown migliore).
