# Il giorno della decisione della BCE sulle azioni dell'Eurozona e sulle banche europee
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,10: i giorni della BCE muovono di più ma non in media al rialzo)

## In una riga
Lunghi sull'Euro Stoxx 50 (FEZ) e sulle banche europee (EXV1.DE) solo nei giorni della BCE, come per la Fed.

## Cosa si dice online
Brusa, Savor e Wilson («One Central Bank to Rule Them All», RoF 2020): il premio nei giorni di annuncio c'è per la
Fed, molto meno per le altre banche centrali, BCE compresa. Il sensore del desk vede nei giorni BCE movimenti più ampi
del solito sulle banche europee (32 riunioni dal 2022): qui si guarda se in media sono anche positivi.
Date: riunioni di politica monetaria programmate dal 2002 (2002-2014 mensili, poi ogni 6 settimane).

## L'idea
Regola `giorni_evento` col segnale `riunioni:BCE`; costi 10 pb (EXV1.DE meno liquido di SPY). FEZ è quotato a New
York: la decisione (14:15 CET) arriva prima dell'apertura USA, quindi il giorno dell'annuncio la contiene tutta.

```backtest
universo: [FEZ, EXV1.DE, "riunioni:BCE"]
regola: giorni_evento
parametri: {segnale: "riunioni:BCE"}
prove:
  prima: [1, 2]
  dopo: [0, 1]
direzione: long
costi_bps: 10
```

## Cosa la smentirebbe
Sharpe sotto 0,5 o lontano dal compra e tieni.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,10 sotto 0,50; Sharpe deflazionato 0,33 sotto 0,95 (può essere fortuna); Sharpe 0,10 sotto quello del confronto (0,53) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 0,5% | 9,3% |
| Volatilità annua | 7,2% | 21,0% |
| Sharpe | 0,10 | 0,53 |
| Max drawdown | -17,9% | -46,3% |
| Trade | 266 | 1 |
| Esposizione | 9,0% | 100,0% |

Periodo fuori campione 2011-10-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,33 su 4 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,6 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo FEZ, EXV1.DE, riunioni:BCE (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 0,09, rotazione annua 16,95 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
