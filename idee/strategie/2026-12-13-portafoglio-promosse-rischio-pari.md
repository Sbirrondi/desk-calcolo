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

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 13,5% | 25,5% |
| Volatilità annua | 8,4% | 20,6% |
| Sharpe | 1,55 | 1,21 |
| Max drawdown | -11,2% | -27,9% |
| Trade | 372 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2019-10-17 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 158 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva, vendita-put-filtro-vix; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-05. Pesi medi: rsi2-sp500 44,20%, tendenza-cripto-cinque 8,50%, filtro-200-giorni-nasdaq-leva 6,10%, vendita-put-filtro-vix 41,20%. Correlazione media tra le componenti 0,28. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 158 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -9,5% l'anno dal 2019-10-18, con circa 104,1 ordini l'anno a 2,19 €. SPY tenuto fa 12,1%, SPY a pari rischio 7,2%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,41. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,08.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

