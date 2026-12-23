# Le promosse solide più la bassa volatilità, a rischio pari
Famiglia: strategia · 20/12/2026 · Claude (team quant, 20° giro) · Stato: da rivedere (promossa dal motore, ma il guadagno è nel rumore: Sharpe 1,33 contro 1,30 delle 5 promosse solide e 1,29 delle componenti a pesi uguali, drawdown -10,4% contro -10,9%; in gara nella lega da rivedere accanto al portafoglio delle 5, che resta quello di riferimento)

## In una riga
Il portafoglio delle 5 promosse solide (in gara dal 14/12) con dentro anche i settori USA e i settori europei a
bassa volatilità, promossi e solidi il 20/12; pesi a rischio pari, come il portafoglio di partenza.

## Perché
- Le due strategie nuove sono sempre investite in azioni difensive: dovrebbero correlare poco con RSI2 (entra nei
  ribassi brevi), con le cripto e con il regime macro. Il test dice se aggiungono qualcosa al portafoglio o se sono
  solo «altro mercato azionario».
- Valute G10 (carry e tendenza) non le riprovo: sono state scartate il 13/12 (tendenza −0,13 dal 2007) e la
  letteratura recente dice lo stesso. Riprovarle con parametri diversi sarebbe scegliere sul campione.
- Rischio dichiarato: tutte le componenti sono state scelte perché sono andate bene (bias di selezione). Il confronto
  giusto è il portafoglio delle 5 promosse solide (Sharpe 1,30 al riesame del 14/12): se non lo supera, le due
  strategie stanno meglio da sole nel campionato.

## Regole
- Componenti: le 5 promosse solide più `2026-12-20-settori-bassa-volatilita.md` e
  `2026-12-20-settori-europa-bassa-volatilita.md`, ciascuna con i parametri scelti dalla sua walk-forward.
- Rischio pari: pesi inversi alla volatilità a 250 sedute (con il pavimento della PR 130), ribilanciamento ogni 21.
- Costi 5 punti base sul ribilanciamento, più quelli delle componenti.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
  - 2026-12-20-settori-bassa-volatilita.md
  - 2026-12-20-settori-europa-bassa-volatilita.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
- Sharpe sotto quello delle 5 promosse solide (1,30) o drawdown peggiore di -10,9%: allora le due strategie non
  diversificano e restano solo come concorrenti singole.


## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -25,9% l'anno dal 2020-03-13, con circa 193,9 ordini l'anno a 2,19 €. SPY tenuto fa 14,9%, SPY a pari rischio 8,5%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,3. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,11.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 13,5% | 20,4% |
| Volatilità annua | 9,8% | 15,2% |
| Sharpe | 1,34 | 1,30 |
| Max drawdown | -11,8% | -15,2% |
| Trade | 635 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 273 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: non aggiunge** · dopo le tasse +0,2 punti contro il nucleo, drawdown -16,0% contro -16,3% (nucleo) e -14,5% (nucleo con più Treasury).

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 10,2% |
| Drawdown (settimanale) | -16,3% | -14,5% | -16,0% |
| Mese peggiore | -8,4% | -7,6% | -7,6% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni, settori-bassa-volatilita, settori-europa-bassa-volatilita; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 31,90%, tendenza-cripto-cinque 5,10%, filtro-200-giorni-nasdaq-leva 4,70%, settori-europa-momento 11,40%, regime-macro-azioni 15,50%, settori-bassa-volatilita 15,30%, settori-europa-bassa-volatilita 16,10%. Correlazione media tra le componenti 0,29. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 273 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 807 | 538 | 334 |
| Media netta per seduta (pb) | 6,15 | 4,46 | 4,25 |
| Sharpe strategia | 1,79 | 1,12 | 0,90 |
| Sharpe confronto | 1,49 | 1,14 | 1,04 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
