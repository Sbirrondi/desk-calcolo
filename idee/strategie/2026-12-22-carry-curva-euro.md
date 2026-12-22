# Carry della curva euro: Bund lunghi solo a curva inclinata
Famiglia: strategia · 22/12/2026 · Claude (team quant, regola del nucleo) · Stato: scartata (BOCCIATA: Sharpe 0,15 contro 0,30, 18 trade; regola del nucleo: non aggiunge, −2,3 punti); il carry della curva euro si chiude

## In una riga
Titoli di Stato dell'area euro: si tengono le scadenze 7-10 anni e 15-30 anni quando il Bund decennale rende più del
tasso a 3 mesi tedesco di almeno una soglia; altrimenti tutto sulla scadenza 1-3 anni.

## Perché
- Carry: Koijen, Moskowitz, Pedersen e Vrugt 2018, «Carry»; Fama e Bliss 1987: a curva inclinata allungare la scadenza
  paga un premio, a curva piatta o invertita no.
- Diversa da quelle già provate: la scelta della scadenza sui Treasury (momento e curva) è chiusa dopo due prove; qui
  non c'è il momento, e la curva è quella tedesca. La versione euro col momento è la migliore della famiglia (0,41).
- In euro: per chi investe in euro una gamba in euro che rende toglie anche rischio di cambio. La domanda è
  sempre: **aggiunge al nucleo 70/30 dopo le tasse?** (`config/contributo_nucleo.yaml`).

## Regole, scritte prima della prova
- Ogni 21 sedute. Pendenza = rendimento del Bund a 10 anni (FRED IRLTLT01DEM156N, mensile) meno tasso a 3 mesi
  (FRED IR3TIB01DEM156N), con il ritardo di pubblicazione della sorgente `fred:`. Sopra la soglia: metà IBGM, metà
  IBGL; sotto: tutto IBGS. Due varianti di soglia (0 e 1 punto); la walk-forward sceglie. Costi 10 punti base.
- Strumenti acquistabili da un conto UE: iShares Euro Government Bond 1-3yr (IBGS, IE00B14X4Q57), 7-10yr (IBGM,
  IE00B1FZS806), 15-30yr (IBGL, IE00B1FZS913), su Amsterdam e Xetra in euro. Tasse al 12,5% sulla parte in titoli
  di Stato (da confermare con il commercialista).

```backtest
universo: [IBGM.AS, IBGL.AS, IBGS.AS, "fred:IRLTLT01DEM156N", "fred:IR3TIB01DEM156N"]
regola: pendenza_curva
parametri: {lungo: "fred:IRLTLT01DEM156N", breve: "fred:IR3TIB01DEM156N", rifugio: IBGS.AS, ribilancio: 21}
prove:
  soglia: [0.0, 1.0]
direzione: long
costi_bps: 10
dal: 2007-01-01
```

## Cosa la smentirebbe
- Contributo al nucleo «non aggiunge» (stessa regola della scheda sulla tendenza). Nessun ritocco dopo la prima corsa.

## Backtest (2026-12-22, `desk backtest`)

**Verdetto: BOCCIATA** · solo 18 trade fuori campione (minimo 30); Sharpe fuori campione 0,15 sotto 0,50; Sharpe deflazionato 0,66 sotto 0,95 (può essere fortuna); Sharpe 0,15 sotto quello del confronto (0,30) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 0,7% | 1,5% |
| Volatilità annua | 5,5% | 5,5% |
| Sharpe | 0,15 | 0,30 |
| Max drawdown | -31,5% | -25,0% |
| Trade | 18 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-10-19 → 2026-12-22 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,66 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,6 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,5%, Sharpe 0,30, max drawdown -25,0%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,3%, Sharpe 0,37, max drawdown -16,8%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,30 contro 0,15); pesi medi fissi della strategia (Sharpe 0,37 contro 0,15).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -2,3 punti contro il nucleo, drawdown -16,5% contro -19,5% (nucleo) e -14,7% (nucleo con più Treasury).

| 2011-10-21 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,6% | 9,0% | 8,3% |
| Drawdown (settimanale) | -19,5% | -14,7% | -16,5% |
| Mese peggiore | -8,7% | -7,6% | -8,3% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in euro.

Universo IBGM.AS, IBGL.AS, IBGS.AS, fred:IRLTLT01DEM156N, fred:IR3TIB01DEM156N (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 1,00, rotazione annua 1,53 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1875 | 1215 | 870 |
| Media netta per seduta (pb) | 1,40 | -0,81 | -0,43 |
| Sharpe strategia | 0,92 | -0,42 | -0,13 |
| Sharpe confronto | 0,55 | 0,10 | 0,18 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
