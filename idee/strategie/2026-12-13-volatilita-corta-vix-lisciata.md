# Volatilità corta con il filtro VIX lisciato
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,15, peggio del filtro grezzo)

## In una riga
La volatilità corta su SVXY (da rivedere: Sharpe 0,40, drawdown -56%), con il rapporto VIX/VIX3M lisciato su 5-10
giorni per ridurre i falsi segnali e un'uscita più rapida (sopra 0,95 invece di 1).

## Cosa si dice online
Nei backtest pubblici il filtro grezzo entra ed esce troppo spesso nei mercati nervosi; la media del rapporto e una
soglia di uscita più bassa sono le correzioni più comuni. Attenzione: ogni variante è un tentativo in più e il motore
lo conta.

## L'idea
Entra con la media del rapporto sotto 0,90, esce sopra 0,95 o 1.

```backtest
universo: [SVXY, "^VIX", "^VIX3M"]
regola: struttura_vix
parametri: {soglia: 0.90}
prove:
  media: [5, 10]
  uscita: [0.95, 1.0]
direzione: long
costi_bps: 15
dal: 2011-11-01
```

## Cosa la smentirebbe
Nessun miglioramento rispetto al filtro grezzo.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · solo 16 trade fuori campione (minimo 30); Sharpe fuori campione 0,15 sotto 0,50; Sharpe deflazionato 0,54 sotto 0,95 (può essere fortuna); Sharpe 0,15 sotto quello del confronto (0,32) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -8,8% | -2,7% |
| Volatilità annua | 47,0% | 53,3% |
| Sharpe | 0,15 | 0,32 |
| Max drawdown | -93,0% | -95,2% |
| Trade | 16 | 1 |
| Esposizione | 82,2% | 100,0% |

Periodo fuori campione 2014-11-10 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,54 su 4 tentativi. Costi 15 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SVXY, ^VIX, ^VIX3M (i simboli con ^ sono solo segnali); storia comune dal 2011-11-01. Esposizione lorda media 0,82, rotazione annua 2,57 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
