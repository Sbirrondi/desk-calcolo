# Portafoglio delle strategie promosse a rischio pari
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (retrocessa il 14/12: contiene la vendita di put, retrocessa per fragilità; al riesame Sharpe 1,55; le componenti sono state scelte guardando il loro fuori campione: lo Sharpe 1,70 è ottimista)

## In una riga
Unire le strategie promosse (RSI2 sullo S&P 500, tendenza su 5 cripto, TQQQ sopra la media, vendita di put con filtro
VIX) in un solo portafoglio, con più peso a quelle meno volatili, per avere un rendimento più regolare di ognuna.

## Cosa si dice online
- Combinare strategie poco correlate è il modo più affidabile di alzare lo Sharpe (Grinold e Kahn; i fondi
  multi-strategia). Il «risk parity» tra strategie è lo standard di molti CTA e fondi sistematici.
- Rischio da dichiarare: le componenti sono state scelte perché sono passate. Per questo lo Sharpe deflazionato conta
  tutte le combinazioni esaminate dal desk, non solo quelle delle componenti.

## L'idea
Pesi 1/volatilità a 60 giorni, ribilancio mensile, costi 5 pb sui ribilanciamenti. La RSI2 entra solo nella versione
in chiusura, per non contarla due volte.

```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-13-filtro-200-giorni-nasdaq-leva.md
  - 2026-12-13-vendita-put-filtro-vix.md
regola: rischio_pari
parametri: {vol_finestra: 60, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Sharpe non migliore delle stesse componenti a pesi uguali.


## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -9,5% l'anno dal 2019-10-18, con circa 104,1 ordini l'anno a 2,19 €. SPY tenuto fa 12,1%, SPY a pari rischio 7,2%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,41. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,08.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 11,9% | 25,2% |
| Volatilità annua | 8,2% | 20,6% |
| Sharpe | 1,41 | 1,20 |
| Max drawdown | -11,3% | -27,9% |
| Trade | 373 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2019-10-18 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 273 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: non aggiunge** · dopo le tasse +0,1 punti contro il nucleo, drawdown -17,3% contro -19,5% (nucleo) e -14,5% (nucleo con più Treasury).

| 2019-10-18 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,6% | 6,8% | 8,6% |
| Drawdown (settimanale) | -19,5% | -14,5% | -17,3% |
| Mese peggiore | -8,7% | -7,6% | -7,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, vendita-put-filtro-vix; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 44,30%, tendenza-cripto-cinque 8,20%, filtro-200-giorni-nasdaq-leva 6,20%, vendita-put-filtro-vix 41,40%. Correlazione media tra le componenti 0,28. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 273 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 876 | 572 | 355 |
| Media netta per seduta (pb) | 5,81 | 5,18 | 0,67 |
| Sharpe strategia | 1,66 | 1,55 | 0,27 |
| Sharpe confronto | 1,35 | 1,39 | 0,23 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
