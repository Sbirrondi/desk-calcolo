# RSI a 2 giorni sull'S&P 500 con stop e uscita a tempo
Famiglia: strategia · 16/12/2026 · Claude (cantiere, B-006b) · Stato: da esaminare (il verdetto lo scrive il backtest)

## In una riga
La RSI2 promossa del 13/12 (`2026-12-13-rsi2-sp500.md`) con due uscite in più: stop al 5% sotto l'entrata e
uscita dopo 5 sedute se il rimbalzo non arriva.

## Cosa si dice online
Connors e Alvarez (*Short Term Trading Strategies That Work*, 2008) usano l'uscita sulla RSI o sulla media a 5 e
scrivono che gli stop peggiorano i ritorni alla media sugli indici: si compra proprio quando il prezzo scende.
L'uscita a tempo invece limita i trade che si incagliano. Il backtest dice quale delle due cose pesa di più.

## L'idea
Stessa regola e stesse prove della RSI2 promossa; cambiano solo `stop_pct: 5` e `sedute_max: 5` (stop sulle
chiusure, nessun rientro finché la regola non esce). Un tentativo in più sulla famiglia RSI2.

```backtest
ticker: SPY
regola: rsi_ritorno
parametri: {periodo: 2, filtro: 200}
prove:
  entrata: [5, 10]
  uscita: [60, 70]
direzione: long
costi_bps: 5
dal: 1995-01-01
stop_pct: 5
sedute_max: 5
```

## Cosa la smentirebbe
Sharpe fuori campione sotto quello della RSI2 senza uscite (0,59): allora gli stop non servono e la promossa resta
com'è.

## Backtest (2026-12-16, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,34 sotto 0,50; Sharpe deflazionato 0,92 sotto 0,95 (può essere fortuna); Sharpe 0,34 sotto quello del confronto (0,54) meno 0,10.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 1,7% | 8,9% |
| Volatilità annua | 5,3% | 19,0% |
| Sharpe | 0,34 | 0,54 |
| Max drawdown | -18,9% | -55,2% |
| Trade | 185 | 1 |
| Esposizione | 10,6% | 100,0% |

Periodo fuori campione 2001-05-16 → 2026-12-14 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,92 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 31,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 3023 | 1771 | 1639 |
| Media netta per seduta (pb) | 1,10 | 0,69 | 0,04 |
| Sharpe strategia | 0,45 | 0,31 | 0,04 |
| Sharpe confronto | 0,90 | 0,53 | 0,37 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-16, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
