# Carry sulle valute emergenti, spento quando il VIX sale
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: non esaminabile per ora (FRED risponde 403 sui tassi a 3 mesi del Messico dal 19/12, sia interbancario sia CETES; il 13/12 funzionava)

## In una riga
Lo stesso carry sulle 7 valute emergenti del 13/12 (scartato: Sharpe 0,02, drawdown −45%), ma tutto in liquidità nei giorni
in cui il VIX chiude sopra 20 o 25.

## Perché la riprovo, e cosa cambia
- Il carry paga un premio che è proprio il rischio di crollo: le valute ad alto tasso «scendono in ascensore» quando
  sale l'avversione al rischio (Brunnermeier, Nagel e Pedersen 2008, «Carry trades and currency crashes»; Menkhoff,
  Sarno, Schmeling e Schrimpf 2012: il carry è esposto alla volatilità globale). Il freno del VIX è la versione più
  semplice e nota di questa idea, decisa prima di vedere i dati.
- Universo identico, lira turca compresa (era il test di stress e la tengo: toglierla dopo aver visto che perde sarebbe
  scegliere col senno di poi).
- Dati: dal 19/12 FRED risponde 403 sulla serie interbancaria a 3 mesi del Messico (IR3TIB01MXM156N, usata il 13/12);
  al suo posto il rendimento dei CETES a 3 mesi (IR3TTS01MXM156N, stessa scadenza, titolo di Stato invece di interbancario).
- Codice nuovo (PR 182): `carry(vix_max=...)`, che esce il giorno stesso e non al ribilancio mensile.

## Regole
- Ogni 21 sedute: lungo le `primi` valute con il differenziale di tasso a 3 mesi (OCSE via FRED, ritardo 45 giorni) più
  alto contro il dollaro, corto le `primi` con il più basso; volatilità obiettivo 8%, leva massima 2. Ogni giorno: se il
  VIX chiude sopra `vix_max`, pesi a zero fino a quando torna sotto.
- Varianti: `primi` 1 e 2, `vix_max` 20 e 25 (4 tentativi). Costi 10 punti base (spread delle emergenti).
- Per il PM: solo analisi; con 1.000 € si farebbe con micro future CME sul peso messicano, se il broker li offre.

```backtest
universo: [MXN=X, ZAR=X, PLN=X, HUF=X, CZK=X, KRW=X, TRY=X, ^VIX, "fred:IR3TTS01MXM156N", "fred:IR3TIB01ZAM156N", "fred:IR3TIB01PLM156N", "fred:IR3TIB01HUM156N", "fred:IR3TIB01CZM156N", "fred:IR3TIB01KRM156N", "fred:IR3TIB01TRM156N", "fred:IR3TIB01USM156N"]
tassi:
  MXN=X: ["fred:IR3TIB01USM156N", "fred:IR3TTS01MXM156N"]
  ZAR=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01ZAM156N"]
  PLN=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01PLM156N"]
  HUF=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01HUM156N"]
  CZK=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01CZM156N"]
  KRW=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01KRM156N"]
  TRY=X: ["fred:IR3TIB01USM156N", "fred:IR3TIB01TRM156N"]
regola: carry
parametri: {ribilancio: 21}
prove:
  primi: [1, 2]
  vix_max: [20, 25]
direzione: long_short
vol_obiettivo: 0.08
leva_max: 2.0
costi_bps: 10
dal: 2004-01-01
```

## Cosa la smentirebbe
- Sharpe fuori campione ancora sotto 0,5: il freno toglie i crolli ma il premio residuo non basta (è l'esito che mi
  aspetto più probabile, circa 70%).
- Attenzione: i cambi Yahoo delle emergenti hanno salti sospetti (visto il 13/12 sulla tendenza delle emergenti).
