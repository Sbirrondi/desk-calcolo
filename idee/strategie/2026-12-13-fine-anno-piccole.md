# Effetto di fine anno sulle piccole e medie USA (metà dicembre → fine gennaio)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,29: l'effetto gennaio sulle piccole USA non c'è più dal 2005)

## In una riga
Compra small e mid cap USA dal 15 dicembre al 31 gennaio e resta fuori il resto dell'anno: è la finestra del
«January effect», legato alle vendite fiscali di dicembre e ai riacquisti di inizio anno.

## Cosa si dice online
Rozeff e Kinney (1976) e Keim (1983) trovano che gran parte del premio delle piccole cade a gennaio; studi successivi
(es. Haug e Hirschey 2006) lo vedono ancora vivo, più debole dopo che è diventato noto. Chi lo sfrutta oggi tende ad
anticipare l'entrata a metà dicembre.

## L'idea
Regola `calendario`, pesi uguali su IWM, IJR, MDY; costi 5 pb. Esposizione solo circa 6 settimane l'anno, quindi
lo Sharpe sull'intero anno è penalizzato dai giorni in liquidità (tasso zero dichiarato).

```backtest
universo: [IWM, IJR, MDY]
regola: calendario
parametri: {fine: "01-31"}
prove:
  inizio: ["12-01", "12-15"]
direzione: long
costi_bps: 5
```

## Cosa la smentirebbe
Rendimento della finestra non migliore di quello medio delle stesse settimane negli altri mesi; Sharpe sotto 0,5.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,29 sotto 0,50; Sharpe deflazionato 0,90 sotto 0,95 (può essere fortuna); Sharpe 0,29 sotto quello del confronto (0,48) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,8% | 8,8% |
| Volatilità annua | 7,1% | 23,0% |
| Sharpe | 0,29 | 0,48 |
| Max drawdown | -21,1% | -57,3% |
| Trade | 63 | 1 |
| Esposizione | 13,2% | 100,0% |

Periodo fuori campione 2005-09-20 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,90 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo IWM, IJR, MDY (i simboli con ^ sono solo segnali); storia comune dal 2000-05-26. Esposizione lorda media 0,13, rotazione annua 1,98 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
