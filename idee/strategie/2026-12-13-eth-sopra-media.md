# Ethereum solo sopra la sua media di lungo periodo
Famiglia: strategia · 13/12/2026 · Claude (ricerca) · Stato: fuori gara dal 21/12 (doppione di «tendenza cripto cinque», correlazione 0,78; 0,86 con tendenza cripto tra le curve: in campionato resta la migliore della famiglia). Prima: da rivedere (29 trade su 30 minimi)

## Cosa si dice online
- ETH ha perso il 71% dal massimo dell'agosto 2025; deflussi dagli ETF per 16 sedute e liquidazioni per 780 M$ il 5/12
  ([TradingNews, 8/12](https://www.tradingnews.com/news/ethereum-eth-usd-holds-1444-after-1242-low-break-of-1517-opens-1663-usd-target)).
- I filtri di tendenza sulle crypto sono popolari tra i trader sistematici perché le crypto hanno ribassi lunghi e
  volatili, lo stesso motivo per cui la regola funziona sulla leva. **Dove siamo diversi:** non lo assumiamo, lo
  misuriamo con walk-forward e Sharpe deflazionato.

## L'idea
- **Universo:** ETH-USD (per il PM: l'ETN ETHW.AS che già tiene).
- **Segnale:** chiusura sopra la media semplice di 100, 150 o 200 giorni → lungo dalla seduta dopo; sotto → liquidità.
- **Taglia:** quella della posizione attuale; nessuna leva. **Costi:** 20 pb per cambio (spread degli ETN crypto).
- **Ipotesi:** i crolli delle crypto arrivano in tendenze ribassiste lunghe; stare fuori evita la parte peggiore.
- **Oggi:** ETH 1.458 $ contro una media a 200 giorni di 2.059 $ (12/12) → **fuori**.
- Limite noto: il motore annualizza su 252 giorni anche se le crypto trattano 365 giorni l'anno; i rapporti tra
  strategia e compra e tieni restano confrontabili.

```backtest
ticker: ETH-USD
regola: sopra_media
parametri: {finestra: 200}
prove:
  finestra: [100, 150, 200]
direzione: long
costi_bps: 20
dal: 2017-11-10
```

## Cosa la smentirebbe
Verdetto diverso da PROMOSSA, oppure vantaggio che dipende solo dal 2018 o dal 2022.

## Lettura del desk (Claude, 13/12)
Promettente ma non ancora provata: fuori campione Sharpe 0,72 contro 0,64 e drawdown -64% contro -79%, con 29 trade (ne servono 30). Prossimo passo: rifarla con storia giornaliera più lunga o su BTC-USD come controllo. Per oggi la regola direbbe «fuori» da ETH (1.458 $ contro una media a 200 giorni di ~2.059 $).

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · solo 29 trade fuori campione (minimo 30).

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 25,6% | 22,5% |
| Volatilità annua | 48,1% | 65,4% |
| Sharpe | 0,72 | 0,64 |
| Max drawdown | -64,0% | -79,4% |
| Trade | 29 | 1 |
| Esposizione | 54,0% | 100,0% |

Periodo fuori campione 2019-09-06 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 3 tentativi. Costi 20 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Compra e tieni a pari esposizione (54,0% investito, resto in liquidità a tasso zero). Rendimento annuo 17,8%, Sharpe 0,64, max drawdown -55,0%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1281 | 826 | 557 |
| Media netta per seduta (pb) | 27,85 | 4,45 | -4,79 |
| Sharpe strategia | 1,22 | 0,29 | -0,34 |
| Sharpe confronto | 1,12 | 0,11 | 0,28 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
