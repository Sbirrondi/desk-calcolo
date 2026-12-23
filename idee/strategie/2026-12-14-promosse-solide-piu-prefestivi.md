# Le cinque promosse solide più la seduta pre-festivi, a rischio pari
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: da rivedere (riesame dopo la PR 130: i pre-festivi aggiungono poco, Sharpe 1,33 contro 1,30 senza, drawdown -8,4% contro -10,9%)

## In una riga
Lo stesso portafoglio delle cinque promosse solide (file gemello), con in più la seduta prima dei festivi su
SPY, QQQ e IWM, per vedere se una strategia da sola debole (Sharpe 0,43, nel mercato il 7% dei giorni) aggiunge
valore al portafoglio.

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
  - 2026-12-14-prefestivi-indici.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe e drawdown non migliori del file gemello senza pre-festivi (2026-12-14-promosse-solide-rischio-pari).


## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -47,2% l'anno dal 2020-03-13, con circa 328,5 ordini l'anno a 2,19 €. SPY tenuto fa 14,3%, SPY a pari rischio 7,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,04. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,11.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,2% | 20,2% |
| Volatilità annua | 6,6% | 15,8% |
| Sharpe | 1,36 | 1,25 |
| Max drawdown | -9,9% | -17,0% |
| Trade | 1090 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,97 su 273 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,6 punti contro il nucleo, drawdown -16,2% contro -16,3% (nucleo) e -14,5% (nucleo con più Treasury).

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 9,4% |
| Drawdown (settimanale) | -16,3% | -14,5% | -16,2% |
| Mese peggiore | -8,4% | -7,6% | -7,4% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni, prefestivi-indici; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 27,00%, tendenza-cripto-cinque 4,30%, filtro-200-giorni-nasdaq-leva 4,00%, settori-europa-momento 9,50%, regime-macro-azioni 13,00%, prefestivi-indici 42,20%. Correlazione media tra le componenti 0,22. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 273 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 807 | 538 | 334 |
| Media netta per seduta (pb) | 4,25 | 2,86 | 3,10 |
| Sharpe strategia | 1,67 | 1,01 | 1,26 |
| Sharpe confronto | 1,39 | 1,19 | 0,97 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
