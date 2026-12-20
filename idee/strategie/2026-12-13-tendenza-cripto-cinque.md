# Cinque cripto solo sopra la media di lungo periodo
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: promossa (Sharpe 0,88 contro 0,68, drawdown -55% contro -78%, 82 trade; ultimo blocco 2025-26 negativo, -0,39) → paper trading

## In una riga
La tendenza cripto (da rivedere con BTC+ETH per soli 27 trade) estesa a BTC, ETH, XRP, LTC e ADA, per avere più
trade e meno dipendenza da due monete.

## Cosa si dice online
Liu e Tsyvinski (RFS 2021) trovano il momento nel mercato cripto in generale, non solo su Bitcoin. Rischio: le
monete minori hanno code peggiori e liquidità più bassa (costi messi a 30 pb).

## L'idea
Ogni moneta lunga sopra la sua media a 50, 100 o 200 giorni, pesi 1/volatilità, ribilancio settimanale.

```backtest
universo: [BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  media: [50, 100, 200]
direzione: long
costi_bps: 30
dal: 2017-11-10
```

## Cosa la smentirebbe
Sharpe non migliore della versione a due monete o drawdown oltre il 70%.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 35,4% | 25,1% |
| Volatilità annua | 47,8% | 70,4% |
| Sharpe | 0,88 | 0,68 |
| Max drawdown | -55,0% | -77,8% |
| Trade | 82 | 1 |
| Esposizione | 68,6% | 100,0% |

Periodo fuori campione 2019-09-05 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 3 tentativi. Costi 30 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 9,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD (i simboli con ^ sono solo segnali); storia comune dal 2017-11-10. Esposizione lorda media 0,47, rotazione annua 5,02 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.

## Robustezza (2026-12-20, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"vol_finestra": 60, "ribilancio": 5, "media": 100}`, Sharpe su tutta la storia 0,85.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,75 a 0,84.
- Sottoperiodi (strategia / confronto): 2018-2021 1,35 / 0,99; 2021-2024 0,64 / 0,36; 2024-2026 0,43 / 0,21.
- Costi doppi: Sharpe fuori campione 0,82 (con i costi normali 0,86).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 451,56 pb per unità scambiata (la scheda ne usa 30 pb, margine 15,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 226 tentativi di tutto il desk: 0,98 (informativo: il verdetto usa i tentativi del file).
