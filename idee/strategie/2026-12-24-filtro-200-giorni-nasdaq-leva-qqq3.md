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

## Backtest (2026-12-24, `desk backtest`)

**Verdetto: DA RIVEDERE** · supera le soglie del motore, ma non aggiunge al nucleo: dopo le tasse +5,1 punti contro il nucleo, drawdown -24,6% contro -19,5% (nucleo) e -14,7% (nucleo con più Treasury).

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 41,4% | 34,0% |
| Volatilità annua | 43,8% | 60,8% |
| Sharpe | 1,01 | 0,79 |
| Max drawdown | -43,7% | -81,3% |
| Trade | 30 | 1 |
| Esposizione | 75,4% | 100,0% |

Periodo fuori campione 2015-10-19 → 2026-12-24 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 1 tentativi. Costi 25 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 14 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Compra e tieni a pari esposizione (75,4% investito, resto in liquidità a tasso zero). Rendimento annuo 29,1%, Sharpe 0,79, max drawdown -69,6%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse +5,1 punti contro il nucleo, drawdown -24,6% contro -19,5% (nucleo) e -14,7% (nucleo con più Treasury).

| 2015-10-23 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,3% | 6,7% | 13,4% |
| Drawdown (settimanale) | -19,5% | -14,7% | -24,6% |
| Mese peggiore | -8,7% | -7,6% | -11,0% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1233 | 947 | 648 |
| Media netta per seduta (pb) | 15,93 | 21,09 | 15,67 |
| Sharpe strategia | 0,86 | 1,10 | 1,36 |
| Sharpe confronto | 0,91 | 0,67 | 0,85 |
| Esito sullo Sharpe | favorevole | favorevole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
