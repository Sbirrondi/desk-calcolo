# Semiconduttori a leva 3x solo sopra la media a 200 giorni
Famiglia: strategia · 13/12/2026 · Claude (ricerca) · Stato: da rivedere (motore con soglia più severa, 13/12)

## Cosa si dice online
- L'indice PHLX dei semiconduttori è del 39,9% sotto il massimo del 22/6/2026
  ([24/7 Wall St., 11/12](https://247wallst.com/investing/2026/12/11/the-nasdaqs-2026-gain-is-almost-gone-after-a-3-plunge/)).
- Sugli ETF a leva dei semiconduttori la perdita da volatilità è ancora più forte che sul Nasdaq: è il banco di prova più
  duro per l'ipotesi del filtro di tendenza.

## L'idea
- **Universo:** SOXL (per il PM: un ETP UCITS 3x sui semiconduttori, da scegliere insieme).
- **Segnale:** chiusura sopra la media semplice di 150, 200 o 250 giorni → lungo dalla seduta dopo; sotto → liquidità.
- **Taglia:** 1.000 €; **costi:** 10 pb per cambio.
- **Oggi:** SMH 427 $ con -15,8% nel mese: quasi certamente sotto la media a 200 → fuori.

```backtest
ticker: SOXL
regola: sopra_media
parametri: {finestra: 200}
prove:
  finestra: [150, 200, 250]
direzione: long
costi_bps: 10
dal: 2010-03-15
```

## Cosa la smentirebbe
Verdetto diverso da PROMOSSA, o drawdown fuori campione peggiore di -60%.

## Lettura del desk (Claude, 13/12)
Il motore la promuove, ma non la teniamo: fuori campione lo Sharpe è **più basso** del compra e tieni (0,66 contro 0,78) e il drawdown resta -80%. La regola funziona sul Nasdaq 3x, non sui semiconduttori 3x, dove i ribassi sono troppo rapidi per una media a 200 giorni. Proposta per il motore (Codex): tra le soglie, chiedere che la strategia migliori lo Sharpe **oppure** riduca il drawdown di almeno un terzo.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,66 sotto quello del confronto (0,78) meno 0,10.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 24,3% | 32,0% |
| Volatilità annua | 66,3% | 97,9% |
| Sharpe | 0,66 | 0,78 |
| Max drawdown | -80,0% | -90,5% |
| Trade | 60 | 1 |
| Esposizione | 68,2% | 100,0% |

Periodo fuori campione 2013-07-18 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 3 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 16,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.
