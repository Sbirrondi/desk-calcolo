# Tendenza su più mercati fuori dalle azioni, come diversificante del nucleo
Famiglia: strategia · 22/12/2026 · Claude (team quant, regola del nucleo) · Stato: fuori gara dal 22/12 (da rivedere per il motore: 0,36 contro 0,27 dei pesi uguali, drawdown −11% contro −25%; regola del nucleo: non aggiunge, con il 20% del conto rende come mettere quel 20% in Treasury, −1,4 punti contro il nucleo pieno; non può essere promossa, quindi non gareggia)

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

## Backtest (2026-12-22, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,36 sotto 0,50; Sharpe deflazionato 0,88 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,5% | 3,6% |
| Volatilità annua | 5,5% | 8,7% |
| Sharpe | 0,36 | 0,27 |
| Max drawdown | -10,6% | -25,2% |
| Trade | 63 | 1 |
| Esposizione | 90,0% | 100,0% |

Periodo fuori campione 2011-02-11 → 2026-12-22 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,88 su 2 tentativi. Costi 10 bps per cambio. Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (58,2% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 2,8%, Sharpe 0,27, max drawdown -15,3%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (58,2% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 2,7%, Sharpe 0,26, max drawdown -10,9%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,4 punti contro il nucleo, drawdown -15,1% contro -19,5% (nucleo) e -14,7% (nucleo con più Treasury).

| 2011-02-11 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,1% | 8,7% | 8,7% |
| Drawdown (settimanale) | -19,5% | -14,7% | -15,1% |
| Mese peggiore | -8,7% | -7,6% | -6,7% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo GLD, TLT, IEF, DBC (i simboli con ^ sono solo segnali); storia comune dal 2007-03-01. Esposizione lorda media 0,58, rotazione annua 2,74 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1915 | 1191 | 883 |
| Media netta per seduta (pb) | 1,16 | 2,11 | 1,02 |
| Sharpe strategia | 0,28 | 0,66 | 0,16 |
| Sharpe confronto | 0,33 | 0,63 | -0,23 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
