# Tendenza sulle azioni fuori dagli USA: Europa, Giappone, Pacifico ed emergenti solo quando salgono
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: BOCCIATA (23/12: fuori campione dal 7/2009 Sharpe 0,22 contro 0,46 dei quattro mercati a pesi uguali, 2,0% l'anno contro 14,5% di SPY tenuto, drawdown −37% contro −34%. Famiglia chiusa)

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

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,22 sotto 0,50; Sharpe deflazionato 0,75 sotto 0,95 (può essere fortuna); Sharpe 0,22 sotto quello del confronto (0,47) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,0% | 7,1% |
| Volatilità annua | 12,7% | 18,5% |
| Sharpe | 0,22 | 0,47 |
| Max drawdown | -36,6% | -34,8% |
| Trade | 74 | 1 |
| Esposizione | 79,9% | 100,0% |

Periodo fuori campione 2009-07-17 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,75 su 2 tentativi. Costi 40 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (65,4% investito, resto in liquidità a tasso zero). Rendimento annuo 5,0%, Sharpe 0,47, max drawdown -23,6%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (65,4% investito, resto in liquidità a tasso zero). Rendimento annuo 5,1%, Sharpe 0,47, max drawdown -23,5%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,47 contro 0,22); pesi medi fissi della strategia (Sharpe 0,47 contro 0,22).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,9 punti contro il nucleo, drawdown -20,6% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2009-07-17 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,8% | 9,3% | 8,9% |
| Drawdown (settimanale) | -19,5% | -14,9% | -20,6% |
| Mese peggiore | -8,7% | -7,6% | -10,7% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo VGK, EWJ, EPP, EEM (i simboli con ^ sono solo segnali); storia comune dal 2005-03-10. Esposizione lorda media 0,65, rotazione annua 3,02 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2258 | 1245 | 883 |
| Media netta per seduta (pb) | 1,44 | 1,45 | -0,24 |
| Sharpe strategia | 0,27 | 0,33 | -0,04 |
| Sharpe confronto | 0,29 | 0,63 | 0,61 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
