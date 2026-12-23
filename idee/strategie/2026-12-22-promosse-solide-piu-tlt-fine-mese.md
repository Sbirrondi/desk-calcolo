# Le promosse solide più i Treasury a fine mese, a rischio pari
Famiglia: strategia · 22/12/2026 · Claude (team quant) · Stato: PROMOSSA dal motore, variante in prova (Sharpe 1,33 contro 1,30 delle 5 promosse solide, drawdown -6,5% contro -10,9%, rendimento 8,7% contro 12,7%; il riferimento resta il portafoglio delle 5)

## In una riga
Il portafoglio delle 5 promosse solide con dentro anche «TLT a fine mese», l'unica dei cinque candidati
diversificanti che passa la regola scritta prima (`analisi/claude/2026-12-22-diversificanti-regola.md`).

## Perché
- Al rischio pari manca varietà: quattro componenti su cinque sono azioni USA o cripto. TLT a fine mese sta in
  Treasury lunghi solo nelle ultime sedute del mese (esposizione media 14%) e correla 0,02 con il portafoglio.
- Ricostruzione settimanale con costi doppi: Sharpe da 1,37 a 1,42 dal 2020 e da 0,84 a 0,99 dal 2014;
  drawdown da −11,1% a −6,1% dal 2020.
- Rischio dichiarato: la robustezza del 20/12 la dà FRAGILE (Sharpe 0,33 con i costi doppi) e nel 2018-2026 lo
  Sharpe è sceso a 0,24. Il guadagno viene soprattutto dalla volatilità più bassa: il rendimento annuo scende.

## Regole
- Componenti: le 5 promosse solide più `2026-12-20-tlt-fine-mese.md`, ciascuna con i parametri scelti dalla sua
  walk-forward.
- Rischio pari: pesi inversi alla volatilità a 250 sedute (con il pavimento della PR 130), ribilanciamento ogni 21.
- Costi 5 punti base sul ribilanciamento, più quelli delle componenti. Sul conto UE: IS04.DE (stesso fondo di
  IDTL.L), commissione minima Xetra 1,25 € = 6 pb su 2.000 €.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
  - 2026-12-20-tlt-fine-mese.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
- Sharpe sotto quello delle 5 promosse solide o drawdown peggiore, nel backtest del motore o nel paper.
- TLT a fine mese con Sharpe negativo nei primi 12 mesi di paper: allora il calo del 2018-2026 continua.

## Backtest (2026-12-22, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,7% | 19,5% |
| Volatilità annua | 6,4% | 15,2% |
| Sharpe | 1,33 | 1,25 |
| Max drawdown | -6,5% | -13,9% |
| Trade | 752 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 257 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni, tlt-fine-mese; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 28,00%, tendenza-cripto-cinque 4,40%, filtro-200-giorni-nasdaq-leva 4,10%, settori-europa-momento 9,90%, regime-macro-azioni 17,80%, tlt-fine-mese 35,80%. Correlazione media tra le componenti 0,17. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 257 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 807 | 538 | 334 |
| Media netta per seduta (pb) | 4,26 | 2,78 | 2,19 |
| Sharpe strategia | 1,61 | 1,07 | 1,00 |
| Sharpe confronto | 1,39 | 1,20 | 0,92 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -32,8% l'anno dal 2020-03-13, con circa 221,7 ordini l'anno a 2,19 €. SPY tenuto fa 14,9%, SPY a pari rischio 7,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,07. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,11.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

