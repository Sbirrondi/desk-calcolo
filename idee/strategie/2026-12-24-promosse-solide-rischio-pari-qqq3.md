# Le cinque promosse solide a rischio pari (base del confronto con i pre-festivi), versione comprabile da un conto UE (QQQ3 al posto di TQQQ)
Famiglia: strategia · 24/12/2026 · Claude (team strategie algo) · Stato: da rivedere (versione comprabile da un conto UE di 2026-12-14-promosse-solide-rischio-pari; in gara dal 24/12, accanto all'originale)

## In una riga
La stessa combinata di `2026-12-14-promosse-solide-rischio-pari`, con la componente Nasdaq a leva eseguita su QQQ3 (ETN con KID, Londra) invece
che su TQQQ, che un conto UE non può comprare. Le altre componenti restano quelle dell'originale (in paper sugli
ETF USA, che hanno equivalenti UCITS misurati in `desk/ucits.py`). Misura dell'equivalente in
analisi/claude/2026-12-24-equivalenti-ue-verdetto.md.

## L'idea
```backtest
componenti:
  - 2026-12-13-rsi2-sp500.md
  - 2026-12-13-tendenza-cripto-cinque.md
  - 2026-12-24-filtro-200-giorni-nasdaq-leva-qqq3.md
  - 2026-12-13-settori-europa-momento.md
  - 2026-12-13-regime-macro-azioni.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Le stesse soglie dell'originale; in più, scarto della componente QQQ3 dal TQQQ oltre 6 punti l'anno.

## Backtest (2026-12-24, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 15,2% | 26,4% |
| Volatilità annua | 10,3% | 18,2% |
| Sharpe | 1,42 | 1,38 |
| Max drawdown | -13,4% | -19,8% |
| Trade | 495 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 275 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: aggiunge** · rende +0,4 punti in più del nucleo dopo le tasse.

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 10,4% |
| Drawdown (settimanale) | -16,3% | -14,5% | -16,5% |
| Mese peggiore | -8,4% | -7,6% | -7,6% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva-qqq3, settori-europa-momento, regime-macro-azioni; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 46,00%, tendenza-cripto-cinque 7,50%, filtro-200-giorni-nasdaq-leva-qqq3 7,10%, settori-europa-momento 16,80%, regime-macro-azioni 22,60%. Correlazione media tra le componenti 0,25. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 275 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 800 | 529 | 330 |
| Media netta per seduta (pb) | 6,70 | 6,09 | 3,27 |
| Sharpe strategia | 1,63 | 1,47 | 0,83 |
| Sharpe confronto | 1,38 | 1,58 | 1,08 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
