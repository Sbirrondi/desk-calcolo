# Volatilità implicita contro realizzata: volatilità corta (SVXY) solo quando il VIX paga
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,27, drawdown -93%: il 5/2/2018 non si evita)

## In una riga
Si sta in SVXY solo quando il VIX è sopra la volatilità realizzata dello S&P 500 (premio per il rischio di
volatilità positivo); quando la realizzata supera l'implicita il mercato è in stress e si esce.

## Cosa si dice online
Il premio per il rischio di volatilità (Carr e Wu 2009; Bollerslev, Tauchen e Zhou 2009) è positivo quasi sempre e
diventa negativo nelle crisi. Usarlo come filtro di uscita è una pratica comune (es. «VRP timing»).
Limite dichiarato: SVXY ha cambiato leva nel 2018 (da -1x a -0,5x) e ha perso oltre l'80% il 5/2/2018.

## L'idea
Universo [SVXY, ^VIX, ^GSPC]: ^VIX e ^GSPC sono solo segnali. Regola `premio_volatilita` (nuova). Costi 5 pb.

```backtest
universo: [SVXY, ^VIX, ^GSPC]
regola: premio_volatilita
prove:
  finestra: [10, 20]
  soglia: [0.0, 0.02]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino a quello di SVXY tenuto sempre o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,27 sotto 0,50; Sharpe deflazionato 0,76 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -3,9% | -0,3% |
| Volatilità annua | 49,1% | 53,4% |
| Sharpe | 0,27 | 0,36 |
| Max drawdown | -93,3% | -95,2% |
| Trade | 105 | 1 |
| Esposizione | 83,6% | 100,0% |

Periodo fuori campione 2014-10-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,76 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SVXY, ^VIX, ^GSPC (i simboli con ^ sono solo segnali); storia comune dal 2011-10-04. Esposizione lorda media 0,84, rotazione annua 17,14 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
