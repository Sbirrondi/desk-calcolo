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

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,5% | 19,4% |
| Volatilità annua | 6,2% | 15,3% |
| Sharpe | 1,33 | 1,24 |
| Max drawdown | -8,4% | -15,3% |
| Trade | 1108 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-11 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,97 su 158 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, settori-europa-momento, regime-macro-azioni, prefestivi-indici; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-05. Pesi medi: rsi2-sp500 26,00%, tendenza-cripto-cinque 4,10%, filtro-200-giorni-nasdaq-leva 3,80%, settori-europa-momento 9,10%, regime-macro-azioni 16,40%, prefestivi-indici 40,50%. Correlazione media tra le componenti 0,19. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 158 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -47,2% l'anno dal 2020-03-13, con circa 328,5 ordini l'anno a 2,19 €. SPY tenuto fa 14,3%, SPY a pari rischio 7,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,04. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,11.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

