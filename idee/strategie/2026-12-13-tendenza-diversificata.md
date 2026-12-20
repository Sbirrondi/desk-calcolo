# Trend following diversificato in stile CTA (lungo e corto, a volatilità costante)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (BOCCIATA: Sharpe 0,20 contro 0,72 dei pesi uguali dal 2011; 8 ETF sono troppo pochi per un CTA)

## In una riga
Su azioni, obbligazioni, oro, materie prime e dollaro: lunghi su ciò che sale da 3-12 mesi, corti su ciò che scende,
pesi in proporzione inversa alla volatilità, esposizione scalata verso il 10% di volatilità annua.

## Cosa si dice online
- Time-series momentum: Moskowitz, Ooi e Pedersen (JFE 2012) e Hurst, Ooi e Pedersen («A Century of Evidence on
  Trend-Following Investing», 2017) lo trovano positivo in ogni decennio dal 1880, con i guadagni migliori nelle crisi
  (2008, 2022). Studi recenti di replica dei CTA (es. [arXiv 2507.15876](https://arxiv.org/html/2507.15876v1),
  luglio 2025) confermano che segnali lenti e veloci catturano gran parte dei rendimenti dei fondi.
- La critica forte: dal 2009 al 2021 il trend following ha reso poco (molti CTA hanno chiuso) e alcuni dubitano che il
  premio esista ancora ([Dickens, «Contra time-series momentum»](https://buttondown.com/mdickens/archive/contra-time-series-momentum-is-it-there/)).
  Con 8 ETF siamo molto meno diversificati di un CTA vero (che usa 50-100 futures).

## L'idea
Segnale: segno del rendimento a 63, 126 o 252 sedute. Pesi 1/volatilità a 60 giorni, lordo 1, ribilancio
settimanale; poi scala verso il 10% di volatilità annua senza leva (leva massima 1). Corti con ETF: per il PM sarebbero
vendite allo scoperto o ETF inversi (da valutare).

```backtest
universo: [SPY, EFA, EEM, TLT, IEF, GLD, DBC, UUP]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  finestra: [63, 126, 252]
direzione: long_short
vol_obiettivo: 0.10
leva_max: 1.0
costi_bps: 10
dal: 2007-03-01
```

## Cosa la smentirebbe
Sharpe fuori campione sotto 0,5 o risultato tutto nel 2008 e nel 2022.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,20 sotto 0,50; Sharpe deflazionato 0,73 sotto 0,95 (può essere fortuna); Sharpe 0,20 sotto quello del confronto (0,72) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,0% | 5,6% |
| Volatilità annua | 6,1% | 8,0% |
| Sharpe | 0,20 | 0,72 |
| Max drawdown | -16,6% | -15,8% |
| Trade | 749 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-02-09 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,73 su 3 tentativi. Costi 10 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo SPY, EFA, EEM, TLT, IEF, GLD, DBC, UUP (i simboli con ^ sono solo segnali); storia comune dal 2007-03-01. Esposizione lorda media 0,98, rotazione annua 13,09 volte il capitale, volatilità obiettivo 10,0% con leva massima 1,00. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
