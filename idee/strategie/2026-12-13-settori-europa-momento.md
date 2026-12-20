# Momento dei settori europei (STOXX Europe 600)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: promossa → paper trading (margine sottile: Sharpe 0,68 contro 0,65, drawdown -33% contro -37%; rendimenti in euro)

## In una riga
Ogni mese compra i 3 settori europei con il miglior rendimento degli ultimi 6-12 mesi (escluso l'ultimo mese).

## Cosa si dice online
Moskowitz e Grinblatt (1999) mostrano che gran parte del momento azionario è momento di settore; le rotazioni
settoriali europee per momento sono un prodotto standard (es. indici STOXX sector momentum). Il desk ha già provato
la rotazione dei settori USA (da rivedere) e dei paesi europei (da rivedere).

## L'idea
ETF iShares STOXX Europe 600 settoriali quotati a Xetra (in euro): banche, tecnologia, salute, risorse di base,
petrolio e gas, alimentari, beni industriali, utility, telecomunicazioni, auto, assicurazioni, beni per la casa.
Regola `momento_relativo`, primi 3, ribilancio mensile, costi 15 pb.

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE]
regola: momento_relativo
parametri: {salto: 21, primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Sharpe non vicino a quello dei 12 settori a pesi uguali o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,8% | 9,7% |
| Volatilità annua | 17,3% | 16,2% |
| Sharpe | 0,68 | 0,65 |
| Max drawdown | -33,1% | -36,9% |
| Trade | 116 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-10-11 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 2 tentativi. Costi 15 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 1,00, rotazione annua 4,93 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.

## Robustezza (2026-12-20, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"salto": 21, "primi": 3, "ribilancio": 21, "finestra": 252}`, Sharpe su tutta la storia 0,60.
- Parametri vicini (±25% gli interi, ±10% i decimali, 8 prove): Sharpe da 0,50 a 0,57.
- Sottoperiodi (strategia / confronto): 2008-2014 0,77 / 0,73; 2014-2020 0,28 / 0,40; 2020-2026 0,74 / 0,84.
- Costi doppi: Sharpe fuori campione 0,61 (con i costi normali 0,67).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 178,77 pb per unità scambiata (la scheda ne usa 15 pb, margine 11,9 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 233 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).
