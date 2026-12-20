# Deriva dopo gli utili sulle 40 grandi aziende USA (SUE dalla SEC)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: scartata (Sharpe 0,77 contro 0,92 delle 40 a pesi uguali dal 2015, stesso drawdown: sulle grandi aziende la deriva non c'è più, come dice Martineau 2022)

## In una riga
Comprare le 5-8 grandi aziende USA con la sorpresa degli utili più forte dell'ultimo trimestre e tenerle circa tre
mesi: il mercato incorpora le sorprese con lentezza (post-earnings announcement drift).

## Cosa si dice online
- È l'anomalia più antica e studiata (Ball e Brown 1968; Bernard e Thomas 1989). Studi recenti (Martineau, «Rest in
  peace post-earnings announcement drift», Critical Finance Review 2022) trovano che sulle grandi aziende è quasi
  sparita dopo il 2006: è proprio quello che vogliamo verificare, perché noi possiamo usare solo titoli liquidi.
- Limiti dichiarati: la sorpresa è calcolata senza il consenso degli analisti (EPS contro un anno prima, metodo di
  Bernard e Thomas); il segnale parte dalla data di deposito del 10-Q/10-K, che arriva giorni o settimane dopo il
  comunicato, quindi perde la parte più veloce della deriva. Dati XBRL SEC dal 2009 circa.

## L'idea
Universo di 40 grandi aziende di tutti i settori. Ogni settimana: lunghi, a pesi uguali, sulle 5 o 8 con la SUE più
alta (solo se positiva), liquidità altrimenti. Confronto: le 40 a pesi uguali. Costi 5 pb.

```backtest
universo: [AAPL, MSFT, AMZN, GOOGL, META, NVDA, JPM, BAC, WFC, XOM, CVX, JNJ, PFE, MRK, UNH, HD, LOW, WMT, COST, PG, KO, PEP, MCD, NKE, DIS, CSCO, INTC, ORCL, IBM, CAT, DE, HON, GE, MMM, BA, UPS, T, VZ, CMCSA, ADBE, "sue:AAPL", "sue:MSFT", "sue:AMZN", "sue:GOOGL", "sue:META", "sue:NVDA", "sue:JPM", "sue:BAC", "sue:WFC", "sue:XOM", "sue:CVX", "sue:JNJ", "sue:PFE", "sue:MRK", "sue:UNH", "sue:HD", "sue:LOW", "sue:WMT", "sue:COST", "sue:PG", "sue:KO", "sue:PEP", "sue:MCD", "sue:NKE", "sue:DIS", "sue:CSCO", "sue:INTC", "sue:ORCL", "sue:IBM", "sue:CAT", "sue:DE", "sue:HON", "sue:GE", "sue:MMM", "sue:BA", "sue:UPS", "sue:T", "sue:VZ", "sue:CMCSA", "sue:ADBE"]
regola: deriva_utili
parametri: {ribilancio: 5, soglia: 0.5}
prove:
  primi: [5, 8]
direzione: long
costi_bps: 5
dal: 2010-06-01
```

## Cosa la smentirebbe
Sharpe non vicino a quello delle 40 a pesi uguali: confermerebbe che sulle grandi aziende la deriva non c'è più.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,77 sotto quello del confronto (0,92) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 13,4% | 14,8% |
| Volatilità annua | 18,5% | 16,6% |
| Sharpe | 0,77 | 0,92 |
| Max drawdown | -29,6% | -32,2% |
| Trade | 433 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2015-04-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo AAPL, MSFT, AMZN, GOOGL, META, NVDA, JPM, BAC, WFC, XOM, CVX, JNJ, PFE, MRK, UNH, HD, LOW, WMT, COST, PG, KO, PEP, MCD, NKE, DIS, CSCO, INTC, ORCL, IBM, CAT, DE, HON, GE, MMM, BA, UPS, T, VZ, CMCSA, ADBE, sue:AAPL, sue:MSFT, sue:AMZN, sue:GOOGL, sue:META, sue:NVDA, sue:JPM, sue:BAC, sue:WFC, sue:XOM, sue:CVX, sue:JNJ, sue:PFE, sue:MRK, sue:UNH, sue:HD, sue:LOW, sue:WMT, sue:COST, sue:PG, sue:KO, sue:PEP, sue:MCD, sue:NKE, sue:DIS, sue:CSCO, sue:INTC, sue:ORCL, sue:IBM, sue:CAT, sue:DE, sue:HON, sue:GE, sue:MMM, sue:BA, sue:UPS, sue:T, sue:VZ, sue:CMCSA, sue:ADBE (i simboli con ^ sono solo segnali); storia comune dal 2012-05-18. Esposizione lorda media 0,98, rotazione annua 8,80 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Avvisi sui dati: XOM: SUE non disponibile (ValueError), mai comprato.
