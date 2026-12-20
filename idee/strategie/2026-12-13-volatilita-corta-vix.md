# Volatilità corta solo in contango (SVXY con il filtro VIX/VIX3M)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata il 20/12 (riprova sul prodotto di oggi, SVXY a −0,5× dal 2018: Sharpe 0,18 contro 0,34, vedi 2026-12-20-vix-corta-mezza-leva; prima: Sharpe 0,40 contro 0,32 con il prodotto −1× fino al 2018)

## In una riga
Incassare il premio per il rischio di volatilità con SVXY (corto sui futures VIX a 1-2 mesi) solo quando il VIX è
sotto il VIX a tre mesi (contango), uscire appena la curva si inverte.

## Cosa si dice online
- Il premio di volatilità esiste da decenni (Carr e Wu, RFS 2009): la volatilità implicita supera di solito quella
  realizzata. Il filtro della struttura a termine è lo standard dei trader retail e dei backtest pubblici (es.
  [QuantConnect, «dual VIX signal»](https://www.quantconnect.com/research/21143/harvesting-the-volatility-risk-premium-with-a-dual-vix-signal/)).
- Il rischio è il salto: il 5 febbraio 2018 XIV ha perso il 96% in una seduta e SVXY l'80%; da allora SVXY ha esposizione
  -0,5x. Il filtro non protegge da un salto dentro la stessa seduta. Il backtest usa i prezzi veri di SVXY, crollo
  incluso.

## L'idea
Rapporto VIX/VIX3M sulla chiusura: entra sotto 0,90 o 0,95, esce sopra 1. Taglia: 1.000 € al massimo, mai di più,
perché la perdita massima possibile è quasi tutta la posta.

```backtest
universo: [SVXY, ^VIX, ^VIX3M]
regola: struttura_vix
parametri: {uscita: 1.0}
prove:
  soglia: [0.90, 0.95]
direzione: long
costi_bps: 15
dal: 2011-11-01
```

## Cosa la smentirebbe
Drawdown oltre l'80% o Sharpe fuori campione sotto 0,5.

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,39 sotto 0,50; Sharpe deflazionato 0,91 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,8% | -2,5% |
| Volatilità annua | 38,7% | 53,2% |
| Sharpe | 0,39 | 0,32 |
| Max drawdown | -56,3% | -95,2% |
| Trade | 54 | 1 |
| Esposizione | 87,3% | 100,0% |

Periodo fuori campione 2014-11-11 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,91 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (87,3% investito, resto in liquidità a tasso zero). Rendimento annuo 1,3%, Sharpe 0,32, max drawdown -90,6%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo SVXY, ^VIX, ^VIX3M (i simboli con ^ sono solo segnali); storia comune dal 2011-11-01. Esposizione lorda media 0,87, rotazione annua 8,77 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1235 | 1066 | 746 |
| Media netta per seduta (pb) | 7,27 | 2,28 | 9,44 |
| Sharpe strategia | 0,49 | 0,14 | 0,60 |
| Sharpe confronto | 0,05 | 0,67 | 0,41 |
| Esito sullo Sharpe | debole | debole | favorevole |

**Sharpe favorevole solo in stress.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
