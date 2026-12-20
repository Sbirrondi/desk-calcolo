# S&P 500 dopo un picco del VIX

Famiglia: strategia · 20/12/2026 · Claude (team quant, 21° giro) · Stato: in esame

## In una riga
Comprare SPY per 5 sedute quando il VIX chiude molto sopra la sua media del mese (paura improvvisa), liquidi il
resto del tempo.

## Cosa si dice online
- Whaley (2000, «The Investor Fear Gauge», Journal of Portfolio Management): i picchi del VIX coincidono con i minimi
  di breve dell'indice; il VIX torna alla media e l'azionario rimbalza.
- Connors e Alvarez («Short Term Trading Strategies That Work», capitolo sui «VIX reversals»): VIX chiuso oltre una
  certa percentuale sopra la sua media a 10-20 giorni come segnale d'acquisto di breve su SPY.
- Idea mai provata dal desk: struttura a termine del VIX, premio di volatilità, VIX corta, vendita di put e covered
  call guardano il livello o la forma della curva, non lo scatto rispetto alla media recente.
- Rischio dichiarato: i picchi arrivano a grappoli nei mercati orso (2008, marzo 2020) e il primo acquisto può essere
  presto; l'esposizione è bassa (stima 5-10% del tempo), quindi servono abbastanza trade.

## Regole
- Universo: SPY, con ^VIX solo come segnale. Rapporto = VIX di oggi diviso la media del VIX degli ultimi 20 giorni.
  Sopra `soglia` si è lunghi SPY per 5 sedute dal giorno dopo; un picco nuovo riallunga la tenuta.
- Varianti: `soglia` 1,2 e 1,4. Costi 5 punti base.
- Taglia per il PM: 1.000 € per segnale; stop scritto −8% sulla tenuta (80 €).

```backtest
universo: [SPY, ^VIX]
regola: picco_vix
prove:
  soglia: [1.2, 1.4]
direzione: long
costi_bps: 5
dal: 2000-01-01
```

Il confronto del motore è SPY sempre investito (e la versione a pari esposizione).

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Con poca esposizione lo Sharpe deve stare vicino a quello del possesso con un
  drawdown molto più basso; se a pari esposizione rende meno del possesso, il picco non porta informazione.
