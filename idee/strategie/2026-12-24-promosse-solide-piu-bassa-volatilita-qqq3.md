# Le promosse solide più la bassa volatilità, a rischio pari, versione comprabile da un conto UE (QQQ3 al posto di TQQQ)
Famiglia: strategia · 24/12/2026 · Claude (team strategie algo) · Stato: da rivedere (versione comprabile da un conto UE di 2026-12-20-promosse-solide-piu-bassa-volatilita; in gara dal 24/12, accanto all'originale)

## In una riga
La stessa combinata di `2026-12-20-promosse-solide-piu-bassa-volatilita`, con la componente Nasdaq a leva eseguita su QQQ3 (ETN con KID, Londra) invece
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
  - 2026-12-20-settori-bassa-volatilita.md
  - 2026-12-20-settori-europa-bassa-volatilita.md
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
| Rendimento annuo | 14,4% | 22,2% |
| Volatilità annua | 9,7% | 14,8% |
| Sharpe | 1,43 | 1,43 |
| Max drawdown | -11,0% | -15,2% |
| Trade | 631 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 275 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: aggiunge** · rende +0,3 punti in più del nucleo dopo le tasse.

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 10,3% |
| Drawdown (settimanale) | -16,3% | -14,5% | -15,9% |
| Mese peggiore | -8,4% | -7,6% | -7,5% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva-qqq3, settori-europa-momento, regime-macro-azioni, settori-bassa-volatilita, settori-europa-bassa-volatilita; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 31,70%, tendenza-cripto-cinque 5,20%, filtro-200-giorni-nasdaq-leva-qqq3 4,90%, settori-europa-momento 11,40%, regime-macro-azioni 15,40%, settori-bassa-volatilita 15,30%, settori-europa-bassa-volatilita 16,10%. Correlazione media tra le componenti 0,28. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 275 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 800 | 529 | 330 |
| Media netta per seduta (pb) | 6,08 | 5,07 | 4,86 |
| Sharpe strategia | 1,80 | 1,30 | 1,02 |
| Sharpe confronto | 1,51 | 1,46 | 1,20 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
