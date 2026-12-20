# Volatilità implicita contro realizzata: S&P 500 solo quando il VIX paga
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,50 come il compra e tieni, drawdown -58%: il filtro non protegge nel 2008)

## In una riga
Si sta in SPY solo quando il VIX è sopra la volatilità realizzata dello S&P 500 (premio per il rischio di
volatilità positivo); quando la realizzata supera l'implicita il mercato è in stress e si esce.

## Cosa si dice online
Il premio per il rischio di volatilità (Carr e Wu 2009; Bollerslev, Tauchen e Zhou 2009) è positivo quasi sempre e
diventa negativo nelle crisi. Usarlo come filtro di uscita è una pratica comune (es. «VRP timing»).

## L'idea
Universo [SPY, ^VIX, ^GSPC]: ^VIX e ^GSPC sono solo segnali. Regola `premio_volatilita` (nuova). Costi 5 pb.

```backtest
universo: [SPY, ^VIX, ^GSPC]
regola: premio_volatilita
prove:
  finestra: [10, 20]
  soglia: [0.0, 0.02]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino a quello di SPY tenuto sempre o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,50 sotto 0,50; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 6,9% | 8,2% |
| Volatilità annua | 16,0% | 19,2% |
| Sharpe | 0,50 | 0,51 |
| Max drawdown | -58,3% | -55,2% |
| Trade | 223 | 1 |
| Esposizione | 84,3% | 100,0% |

Periodo fuori campione 1999-10-29 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 33,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, ^VIX, ^GSPC (i simboli con ^ sono solo segnali); storia comune dal 1993-01-29. Esposizione lorda media 0,84, rotazione annua 16,43 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
