# Portafoglio delle strategie promosse a pesi uguali
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: confronto del portafoglio a rischio pari

## In una riga
Le stesse quattro strategie promosse, un quarto del capitale ciascuna, ribilanciate ogni mese: il controllo della
versione a rischio pari.

## Cosa si dice online
DeMiguel, Garlappi e Uppal («Optimal versus naive diversification», RFS 2009) mostrano che i pesi uguali battono
spesso i pesi «ottimizzati» fuori campione: è il confronto onesto.

## L'idea
Come la [versione a rischio pari](2026-12-13-portafoglio-promosse-rischio-pari.md), con `pesi_uguali`.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-vendita-put-filtro-vix.md
regola: pesi_uguali
parametri: {ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Il confronto qui è con se stessa (pesi uguali giornalieri): conta lo Sharpe assoluto rispetto alle singole componenti.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · drawdown non migliore del confronto.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 25,1% | 25,1% |
| Volatilità annua | 20,5% | 20,5% |
| Sharpe | 1,20 | 1,20 |
| Max drawdown | -27,9% | -27,9% |
| Trade | 372 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2019-09-05 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 84 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, vendita-put-filtro-vix; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-05. Pesi medi: rsi2-sp500 25,00%, tendenza-cripto-cinque 25,00%, filtro-200-giorni-nasdaq-leva 25,00%, vendita-put-filtro-vix 25,00%. Correlazione media tra le componenti 0,28. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 84 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.
