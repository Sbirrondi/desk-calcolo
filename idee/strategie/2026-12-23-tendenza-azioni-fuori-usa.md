# Tendenza sulle azioni fuori dagli USA: Europa, Giappone, Pacifico ed emergenti solo quando salgono
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: in prova

## In una riga
Il nucleo ha solo azioni USA. Questa gamba tiene le azioni di Europa, Giappone, Pacifico ed emergenti solo quando il loro
rendimento a 6 o 12 mesi è positivo, pesate per l'inverso della volatilità; altrimenti liquidità. Si cerca diversificazione
geografica che non porti dentro i crolli.

## Perché
- Trend sulle borse: Moskowitz, Ooi e Pedersen 2012, «Time Series Momentum»; Faber 2007, «A Quantitative Approach to
  Tactical Asset Allocation».
- Famiglia mai provata dal desk così: la tendenza multi-attivo già provata (21/12) metteva insieme azioni, Treasury, oro e
  dollaro e vendeva allo scoperto; qui solo azioni fuori dagli USA e solo al rialzo.
- Limite noto: dal 2009 le azioni fuori dagli USA hanno reso meno dell'S&P 500; può aggiungere difesa più che rendimento.

## Regole, scritte prima della prova (23/12/2026)
- Universo: VGK, EWJ, EPP, EEM. Ogni 21 sedute: lungo ciascuno con rendimento a `finestra` sedute positivo, pesi
  inversi alla volatilità a 60 sedute (esposizione lorda massima 1); i negativi restano in liquidità.
- Varianti dichiarate (2): finestra 126 o 252.
- Costi 40 punti base per unità scambiata (commissione minima di un ordine su una quota di poche centinaia di euro).
- Strumento UE: ETF UCITS su MSCI Europe, MSCI Japan, MSCI Pacific ex Japan e MSCI Emerging Markets (Xetra, EUR).
- Promossa solo con la regola del motore **e** la regola del nucleo (config/contributo_nucleo.yaml), come sopra.

```backtest
universo: [VGK, EWJ, EPP, EEM]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 40
dal: 2005-03-01
```

Il confronto del motore sono i quattro ETF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o nessun contributo al nucleo dopo le tasse.
