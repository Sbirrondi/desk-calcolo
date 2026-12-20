# Santa Claus rally sugli indici
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,15, deflazionato 0,72: la finestra di fine anno non rende più dal 2006)

## In una riga
Azioni solo nelle ultime sedute di dicembre e nelle prime di gennaio (dal 24/12 a inizio gennaio), liquidità il resto
dell'anno. Attuale: la finestra 2026 si apre tra dieci giorni.

## Cosa si dice online
Hirsch (Stock Trader's Almanac, 1972): ultime 5 sedute di dicembre e prime 2 di gennaio, S&P 500 positivo in circa
tre casi su quattro dal 1950. Lakonishok e Smidt (RFS 1988) trovano l'effetto anche su 90 anni di Dow Jones.
Critica: una sola finestra l'anno, quindi ~25 trade in 25 anni, sotto la soglia di 30 del desk: lo esamino per
dichiararlo, sapendo che difficilmente passa.

## L'idea
Regola `calendario` dal 24/12, pesi uguali su SPY, QQQ, DIA, IWM, EFA; costi 5 pb.

```backtest
universo: [SPY, QQQ, DIA, IWM, EFA]
regola: calendario
parametri: {inizio: "12-24"}
prove:
  fine: ["01-03", "01-06"]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non vicino al compra e tieni o troppo pochi trade.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,15 sotto 0,50; Sharpe deflazionato 0,72 sotto 0,95 (può essere fortuna); Sharpe 0,15 sotto quello del confronto (0,58) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 0,3% | 10,1% |
| Volatilità annua | 2,5% | 20,0% |
| Sharpe | 0,15 | 0,58 |
| Max drawdown | -8,3% | -55,2% |
| Trade | 100 | 1 |
| Esposizione | 2,3% | 100,0% |

Periodo fuori campione 2006-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,72 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, QQQ, DIA, IWM, EFA (i simboli con ^ sono solo segnali); storia comune dal 2001-08-27. Esposizione lorda media 0,02, rotazione annua 1,98 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
