# Le cinque promosse solide a rischio pari (base del confronto con i pre-festivi)
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: promossa → paper trading (riesame dopo la PR 130: Sharpe 1,30 contro 1,22 dei pesi uguali, drawdown -10,9%; riesame del 22/12 con NFCI e STLFSI solo dalla pubblicazione e il fine settimana delle cripto: 1,31 contro 1,23, drawdown −13,6%, resta promossa; prende il posto del portafoglio del 13/12, che contiene la vendita di put retrocessa)

## In una riga
Il portafoglio delle strategie promosse e solide alla robustezza (RSI2 S&P 500, 5 cripto, TQQQ sopra media, settori
europei, regime macro), a rischio pari. Serve da base: la stessa cosa con i pre-festivi in più è nel file gemello.

## Cosa si dice online
Combinare strategie poco correlate alza lo Sharpe (Grinold e Kahn). Rischio dichiarato: le componenti sono scelte
perché sono passate, lo Sharpe è ottimista; conta la differenza col file gemello, non il livello.

## L'idea
Pesi 1/volatilità a 250 giorni (con 60 giorni la volatilità dei pre-festivi, fermi quasi sempre, sarebbe spesso zero),
ribilancio mensile, costi 5 pb. Stessi parametri nei due file gemelli.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non migliore delle componenti a pesi uguali.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 14,1% | 23,8% |
| Volatilità annua | 10,5% | 18,7% |
| Sharpe | 1,31 | 1,23 |
| Max drawdown | -13,6% | -19,7% |
| Trade | 499 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 265 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: non aggiunge** · dopo le tasse +0,2 punti contro il nucleo, drawdown -16,6% contro -16,3% (nucleo) e -14,5% (nucleo con più Treasury).

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 10,2% |
| Drawdown (settimanale) | -16,3% | -14,5% | -16,6% |
| Mese peggiore | -8,4% | -7,6% | -7,7% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 46,30%, tendenza-cripto-cinque 7,40%, filtro-200-giorni-nasdaq-leva 6,80%, settori-europa-momento 16,80%, regime-macro-azioni 22,70%. Correlazione media tra le componenti 0,28. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 265 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 807 | 538 | 334 |
| Media netta per seduta (pb) | 6,75 | 5,24 | 2,71 |
| Sharpe strategia | 1,61 | 1,22 | 0,70 |
| Sharpe confronto | 1,36 | 1,21 | 0,88 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -16,4% l'anno dal 2020-03-13, con circa 147,1 ordini l'anno a 2,19 €. SPY tenuto fa 14,9%, SPY a pari rischio 9,2%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,36. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,11.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

