# Momento cross-section sulla watchlist del desk
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 1,14 contro 1,16, drawdown -51% contro -42%; universo scelto oggi)

## In una riga
Ogni mese compra i 5 titoli della watchlist (USA, con almeno 10 anni di storia) con il miglior rendimento degli ultimi
6-12 mesi, escluso l'ultimo mese.

## Cosa si dice online
Momento a 12-1 mesi (Jegadeesh e Titman 1993; Asness, Moskowitz e Pedersen 2013). Su un universo piccolo e
concentrato sulla tecnologia il vantaggio è più rumoroso.

## L'idea
20 titoli USA della watchlist di il PM con storia dal 2012 (esclusi quelli quotati da poco). **Limite forte
dichiarato**: la watchlist è scelta oggi, quindi contiene titoli che sono andati bene (selezione e sopravvivenza); il
confronto a pesi uguali sugli stessi titoli soffre dello stesso difetto, per cui conta il confronto, non il numero
assoluto. Regola `momento_relativo`, costi 10 pb.

```backtest
universo: [NVDA, AVGO, MSFT, AAOI, TER, SSYS, KTOS, ETN, BWXT, RIGL, TSM, MU, AMD, GOOGL, AMZN, META, ORCL, LLY, MARA, GILT]
regola: momento_relativo
parametri: {salto: 21, primi: 5, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
```

## Cosa la smentirebbe
Sharpe non vicino ai 20 titoli a pesi uguali o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 48,0% | 34,9% |
| Volatilità annua | 42,4% | 29,7% |
| Sharpe | 1,14 | 1,16 |
| Max drawdown | -51,4% | -42,3% |
| Trade | 200 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2016-05-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo NVDA, AVGO, MSFT, AAOI, TER, SSYS, KTOS, ETN, BWXT, RIGL, TSM, MU, AMD, GOOGL, AMZN, META, ORCL, LLY, MARA, GILT (i simboli con ^ sono solo segnali); storia comune dal 2013-09-26. Esposizione lorda media 1,00, rotazione annua 7,39 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
