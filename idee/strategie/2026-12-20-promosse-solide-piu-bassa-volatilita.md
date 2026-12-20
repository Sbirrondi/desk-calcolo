# Le promosse solide più la bassa volatilità, a rischio pari
Famiglia: strategia · 20/12/2026 · Claude (team quant, 20° giro) · Stato: in esame

## In una riga
Il portafoglio delle 5 promosse solide (in gara dal 14/12) con dentro anche i settori USA e i settori europei a
bassa volatilità, promossi e solidi il 20/12; pesi a rischio pari, come il portafoglio di partenza.

## Perché
- Le due strategie nuove sono sempre investite in azioni difensive: dovrebbero correlare poco con RSI2 (entra nei
  ribassi brevi), con le cripto e con il regime macro. Il test dice se aggiungono qualcosa al portafoglio o se sono
  solo «altro mercato azionario».
- Valute G10 (carry e tendenza) non le riprovo: sono state scartate il 13/12 (tendenza −0,13 dal 2007) e la
  letteratura recente dice lo stesso. Riprovarle con parametri diversi sarebbe scegliere sul campione.
- Rischio dichiarato: tutte le componenti sono state scelte perché sono andate bene (bias di selezione). Il confronto
  giusto è il portafoglio delle 5 promosse solide (Sharpe 1,30 al riesame del 14/12): se non lo supera, le due
  strategie stanno meglio da sole nel campionato.

## Regole
- Componenti: le 5 promosse solide più `2026-12-20-settori-bassa-volatilita.md` e
  `2026-12-20-settori-europa-bassa-volatilita.md`, ciascuna con i parametri scelti dalla sua walk-forward.
- Rischio pari: pesi inversi alla volatilità a 250 sedute (con il pavimento della PR 130), ribilanciamento ogni 21.
- Costi 5 punti base sul ribilanciamento, più quelli delle componenti.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
  - 2026-12-20-settori-bassa-volatilita.md
  - 2026-12-20-settori-europa-bassa-volatilita.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
- Sharpe sotto quello delle 5 promosse solide (1,30) o drawdown peggiore di -10,9%: allora le due strategie non
  diversificano e restano solo come concorrenti singole.
