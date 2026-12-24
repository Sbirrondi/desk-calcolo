# Nasdaq 100 a leva 3x sopra la media a 200 giorni, versione comprabile da un conto UE (QQQ3)
Famiglia: strategia · 24/12/2026 · Claude (team strategie algo) · Stato: da rivedere (versione comprabile da un conto UE della promossa 2026-12-13-filtro-200-giorni-nasdaq-leva; in gara dal 24/12, accanto all'originale)

## In una riga
Stessa regola dell'originale (TQQQ sopra la sua media a 200 sedute), stesso segnale letto su TQQQ, ma si compra
QQQ3: WisdomTree NASDAQ 100 3x Daily Leveraged (IE00BLRPRL42), ETN con KID quotato a Londra in dollari (QQQ3.L) e a
Milano in euro. Il TQQQ un conto UE al dettaglio non lo può comprare (niente KID).

## Perché regge come equivalente
Misura del 24/12 (analisi/claude/2026-12-24-equivalenti-ue-verdetto.md, Actions del repo pubblico, Yahoo): dal
12/2012 al 12/2026, 168 mesi, correlazione mensile 0,978, beta 0,97, rendimento annuo 39,5% contro 39,6% di TQQQ
(scarto −0,1 punti; Milano in euro −0,6). Quota ~314 $: con 1.000 € si comprano 3 quote, il resto resta liquido.

## L'idea
```backtest
ticker: QQQ3.L
segnale: TQQQ
regola: sopra_media
parametri: {finestra: 200}
prove:
  finestra: [200]
direzione: long
costi_bps: 25
dal: 2013-01-02
```
Costi: 25 pb a lato, come la mappa per un ordine da 1.000 € a Londra (minimo 1,70 $ più spread dichiarato da
verificare) e non i 10 pb dell'originale.

## Cosa la smentirebbe
Scarto dal TQQQ oltre 6 punti l'anno nel paper, o una quota che non si riesce a comprare dal conto.
