# Borse emergenti sopra la media a 200 giorni (controllo del filtro dollaro)
Famiglia: strategia · 16/12/2026 · Claude (fucina, quant) · Stato: controllo (il verdetto lo scrive il backtest)

## In una riga
Controllo chiesto dal critico per `2026-12-16-emergenti-filtro-dollaro.md`: EEM tenuto solo sopra la sua media a
200 sedute, liquidità sotto. Se il filtro sul prezzo di EEM fa quanto il filtro sul dollaro, il dollaro non aggiunge
niente.

## Cosa si dice online
Il filtro di tendenza a 10 mesi sugli indici (Faber, «A Quantitative Approach to Tactical Asset Allocation», 2007)
è la regola semplice con cui ogni filtro macro va confrontato. Il contesto di oggi è nella nota del filtro dollaro.

## L'idea
Un solo tentativo, nessuna griglia: serve come termine di paragone, non come strategia da promuovere.

```backtest
ticker: EEM
regola: sopra_media
parametri: {finestra: 200}
direzione: long
costi_bps: 5
dal: 2007-01-01
```

## Cosa la smentirebbe
È un controllo: si legge insieme all'altra nota. Se il suo Sharpe fuori campione è uguale o migliore di quello del
filtro dollaro, il filtro dollaro va scartato anche se promosso.

## Backtest (2026-12-16, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,13 sotto 0,50; Sharpe deflazionato 0,70 sotto 0,95 (può essere fortuna); Sharpe 0,13 sotto quello del confronto (0,26) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 0,8% | 3,3% |
| Volatilità annua | 13,9% | 21,6% |
| Sharpe | 0,13 | 0,26 |
| Max drawdown | -41,2% | -39,8% |
| Trade | 78 | 1 |
| Esposizione | 61,9% | 100,0% |

Periodo fuori campione 2010-12-27 → 2026-12-14 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,70 su 1 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1948 | 1191 | 877 |
| Media netta per seduta (pb) | 0,63 | -0,08 | 1,94 |
| Sharpe strategia | 0,10 | -0,01 | 0,61 |
| Sharpe confronto | 0,06 | 0,50 | 0,33 |
| Esito sullo Sharpe | debole | debole | favorevole |

**Sharpe favorevole solo in stress.**

Storico settimanale ricostruito al 2026-12-16, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
