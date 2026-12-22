# Tendenza su più mercati fuori dalle azioni, come diversificante del nucleo
Famiglia: strategia · 22/12/2026 · Claude (team quant, regola del nucleo) · Stato: in esame

## In una riga
Su oro, Treasury lunghi, Treasury 7-10 anni e materie prime: si tiene ogni mercato il cui rendimento a 6 o 12 mesi è
positivo, a pesi inversi alla volatilità; gli altri restano in liquidità. Nessuna azione.

## Perché
- Trend su più mercati: Moskowitz, Ooi e Pedersen 2012, «Time Series Momentum»; Hurst, Ooi e Pedersen 2017, «A Century
  of Evidence on Trend-Following». Il trend rende di più proprio quando le azioni crollano a lungo (2008, 2022).
- Diversa dalla tendenza a 8 ETF del 13/12 (bocciata): quella aveva azioni, dollaro e posizioni corte, e si giudicava da
  sola. Qui solo mercati non azionari, solo lunghi o liquidità (un conto UE piccolo non vende allo scoperto gli ETF), e
  la domanda è un'altra: **aggiunge al nucleo 70/30 dopo le tasse?** (`config/contributo_nucleo.yaml`).

## Regole, scritte prima della prova
- Ogni 21 sedute; peso di ogni mercato proporzionale a 1/volatilità a 60 sedute, solo se il rendimento a `finestra`
  sedute è positivo. Due varianti di finestra (126 e 252); la walk-forward sceglie. Costi 10 punti base per cambio.
- Liquidità al tasso dei T-bill (DTB3): in un conto UE la liquidità sarebbe in euro, ma il conto la tiene piccola.
- Strumenti acquistabili da un conto UE: oro Xetra-Gold (4GLD.DE) o iShares Physical Gold (SGLN), Treasury 20+ anni
  IDTL (IE00BSKRJZ44), Treasury 7-10 anni IBTM.MI (IE00B1FZS798), materie prime iShares Diversified Commodity Swap
  (IE00BDFL4P12). Sono la versione UCITS dei quattro ETF USA della prova.

```backtest
universo: [GLD, TLT, IEF, DBC]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 10
liquidita: fred:DTB3
dal: 2007-03-01
```

## Cosa la smentirebbe
- Contributo al nucleo «non aggiunge»: con il 20% del conto non rende 0,3 punti in più del nucleo dopo le tasse, e non
  toglie più drawdown di quanto ne tolga mettere lo stesso 20% in Treasury. Nessun ritocco dopo la prima corsa.
