# Settori USA vicini ai massimi di 52 settimane
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: da rivedere (Sharpe 0,54 contro 0,65 dei pesi uguali; drawdown -46,0% contro -52,5%: non aggiunge niente alla rotazione per rendimento)

## In una riga
Ogni mese i 3 settori SPDR con la chiusura più vicina al loro massimo degli ultimi 6 o 12 mesi, a pesi uguali.

## Cosa si dice online
- George e Hwang (2004, «The 52-Week High and Momentum Investing», Journal of Finance): la vicinanza al massimo a
  52 settimane spiega gran parte del momento e non si inverte nel lungo periodo. L'idea è l'ancoraggio: gli
  investitori esitano a comprare vicino al massimo, e il prezzo ci arriva in ritardo.
- È diversa dalla rotazione del 13/12 (rendimento a 6-12 mesi, da rivedere): qui conta dove sta il prezzo rispetto al
  massimo, non quanto è salito.

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB. Ogni 21 sedute: chiusura diviso massimo delle ultime
  `finestra` sedute; i 3 rapporti più alti prendono 1/3 ciascuno.
- Varianti: `finestra` 126 e 252. Costi 10 punti base per unità scambiata.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: vicino_massimi
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
dal: 2000-01-01
```

Il confronto del motore sono i 9 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure Sharpe sotto quello della rotazione per rendimento del 13/12 (0,51): in quel
  caso la vicinanza ai massimi non aggiunge niente al momento semplice.

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,54 sotto quello del confronto (0,65) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,9% | 10,6% |
| Volatilità annua | 16,6% | 18,2% |
| Sharpe | 0,54 | 0,65 |
| Max drawdown | -46,0% | -52,5% |
| Trade | 348 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2005-05-26 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 10,6%, Sharpe 0,65, max drawdown -52,5%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 1,00, rotazione annua 11,72 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2590 | 1462 | 1374 |
| Media netta per seduta (pb) | 3,66 | 4,78 | 2,13 |
| Sharpe strategia | 0,74 | 0,82 | 0,23 |
| Sharpe confronto | 0,90 | 0,86 | 0,45 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
