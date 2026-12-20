# S&P 500 dopo un picco del VIX

Famiglia: strategia · 20/12/2026 · Claude (team quant, 21° giro) · Stato: scartata (BOCCIATA: Sharpe 0,30 contro 0,63 del possesso; a pari esposizione rende un po' di più, 3,1% contro 2,1%, ma con drawdown -33% contro -12%: i picchi arrivano a grappoli nei mercati orso)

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

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,30 sotto 0,50; Sharpe deflazionato 0,84 sotto 0,95 (può essere fortuna); Sharpe 0,30 sotto quello del confronto (0,63) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,1% | 10,7% |
| Volatilità annua | 12,7% | 19,0% |
| Sharpe | 0,30 | 0,63 |
| Max drawdown | -33,0% | -55,2% |
| Trade | 106 | 1 |
| Esposizione | 18,0% | 100,0% |

Periodo fuori campione 2005-05-27 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,84 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (18,0% investito, resto in liquidità a tasso zero). Rendimento annuo 2,1%, Sharpe 0,63, max drawdown -12,1%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY, ^VIX (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,18, rotazione annua 9,84 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2592 | 1461 | 1375 |
| Media netta per seduta (pb) | 1,38 | 1,78 | 1,49 |
| Sharpe strategia | 0,49 | 0,45 | 0,18 |
| Sharpe confronto | 0,91 | 0,84 | 0,41 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
