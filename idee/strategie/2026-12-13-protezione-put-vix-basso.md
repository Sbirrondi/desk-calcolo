# Protezione con put solo quando costa poco (indice CBOE PPUT quando il VIX è basso)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,47 contro 0,51, drawdown -55% contro -48%: la put comprata a VIX basso non protegge le crisi)

## In una riga
Quando il VIX è basso le put costano poco: si tiene l'S&P 500 protetto da una put 5% fuori dal denaro (indice CBOE
PPUT); quando il VIX è alto la protezione è cara e si tiene l'S&P 500 scoperto.

## Cosa si dice online
Comprare protezione sistematica costa caro nel lungo periodo (Israelov 2017, «Pathetic protection»); comprarla solo
quando la volatilità implicita è bassa riduce il costo, anche se le crisi spesso partono proprio da VIX bassi.

## L'idea
Universo [SPY, cboeidx:PPUT, ^VIX], PPUT negoziabile come proxy (storico CBOE, senza costi delle opzioni:
dichiarato). Regola `scambio_livello`: sopra la soglia SPY, sotto PPUT. Costi 5 pb.

```backtest
universo: [SPY, "cboeidx:PPUT", ^VIX]
negoziabili: ["cboeidx:PPUT"]
regola: scambio_livello
parametri: {segnale: ^VIX, sopra: SPY, sotto: "cboeidx:PPUT", media: 5}
prove:
  soglia: [14, 16]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al confronto o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,47 sotto 0,50; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,5% | 7,2% |
| Volatilità annua | 19,2% | 16,1% |
| Sharpe | 0,47 | 0,51 |
| Max drawdown | -55,2% | -48,3% |
| Trade | 117 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 1999-10-29 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 33,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, cboeidx:PPUT, ^VIX (i simboli con ^ sono solo segnali); storia comune dal 1993-01-29. Esposizione lorda media 1,00, rotazione annua 8,57 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Indici usati come investibili (proxy di ricerca, non comprabili così): cboeidx:PPUT.
