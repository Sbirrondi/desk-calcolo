# Le cinque promosse solide a rischio pari (base del confronto con i pre-festivi)
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: promossa → paper trading (riesame dopo la PR 130: Sharpe 1,30 contro 1,22 dei pesi uguali, drawdown -10,9%; prende il posto del portafoglio del 13/12, che contiene la vendita di put retrocessa)

## In una riga
Il portafoglio delle strategie promosse e solide alla robustezza (RSI2 S&P 500, 5 cripto, TQQQ sopra media, settori
europei, regime macro), a rischio pari. Serve da base: la stessa cosa con i pre-festivi in più è nel file gemello.

## Cosa si dice online
Combinare strategie poco correlate alza lo Sharpe (Grinold e Kahn). Rischio dichiarato: le componenti sono scelte
perché sono passate, lo Sharpe è ottimista; conta la differenza col file gemello, non il livello.

## L'idea
Pesi 1/volatilità a 250 giorni (con 60 giorni la volatilità dei pre-festivi, fermi quasi sempre, sarebbe spesso zero),
ribilancio mensile, costi 5 pb. Stessi parametri nei due file gemelli.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non migliore delle componenti a pesi uguali.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 12,7% | 22,9% |
| Volatilità annua | 9,6% | 18,2% |
| Sharpe | 1,30 | 1,22 |
| Max drawdown | -10,9% | -17,7% |
| Trade | 520 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-11 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 158 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-05. Pesi medi: rsi2-sp500 43,30%, tendenza-cripto-cinque 6,90%, filtro-200-giorni-nasdaq-leva 6,30%, settori-europa-momento 15,60%, regime-macro-azioni 27,90%. Correlazione media tra le componenti 0,24. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 158 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.
