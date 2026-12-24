# Le cinque promosse solide più la seduta pre-festivi, a rischio pari, versione comprabile da un conto UE (QQQ3 al posto di TQQQ)
Famiglia: strategia · 24/12/2026 · Claude (team strategie algo) · Stato: da rivedere (versione comprabile da un conto UE di 2026-12-14-promosse-solide-piu-prefestivi; in gara dal 24/12, accanto all'originale)

## In una riga
La stessa combinata di `2026-12-14-promosse-solide-piu-prefestivi`, con la componente Nasdaq a leva eseguita su QQQ3 (ETN con KID, Londra) invece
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
  - 2026-12-14-prefestivi-indici.md
regola: rischio_pari
parametri: {vol_finestra: 250, ribilancio: 21}
costi_bps: 5
```

## Cosa la smentirebbe
Le stesse soglie dell'originale; in più, scarto della componente QQQ3 dal TQQQ oltre 6 punti l'anno.

## Backtest (2026-12-24, `desk backtest`)

**Verdetto: DA RIVEDERE** · supera le soglie del motore, ma non aggiunge al nucleo: dopo le tasse -0,5 punti contro il nucleo, drawdown -16,2% contro -16,3% (nucleo) e -14,5% (nucleo con più Treasury).

| | Strategia (fuori campione) | Componenti a pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,9% | 22,3% |
| Volatilità annua | 6,5% | 15,3% |
| Sharpe | 1,48 | 1,39 |
| Max drawdown | -9,5% | -17,1% |
| Trade | 1083 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2020-03-12 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 275 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 7,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,5 punti contro il nucleo, drawdown -16,2% contro -16,3% (nucleo) e -14,5% (nucleo con più Treasury).

| 2020-03-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,0% | 7,8% | 9,5% |
| Drawdown (settimanale) | -16,3% | -14,5% | -16,2% |
| Mese peggiore | -8,4% | -7,6% | -7,4% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Componenti: rsi2-sp500, tendenza-cripto-cinque, filtro-200-giorni-nasdaq-leva-qqq3, settori-europa-momento, regime-macro-azioni, prefestivi-indici; rendimenti fuori campione delle loro walk-forward, in comune dal 2019-09-06. Pesi medi: rsi2-sp500 26,90%, tendenza-cripto-cinque 4,40%, filtro-200-giorni-nasdaq-leva-qqq3 4,10%, settori-europa-momento 9,50%, regime-macro-azioni 12,90%, prefestivi-indici 42,10%. Correlazione media tra le componenti 0,20. Trade = somma dei trade delle componenti nell'intero fuori campione. Lo Sharpe deflazionato conta 275 tentativi (tutte le combinazioni esaminate dal desk). Il confronto sono le stesse componenti a pesi uguali.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 800 | 529 | 330 |
| Media netta per seduta (pb) | 4,28 | 3,46 | 3,30 |
| Sharpe strategia | 1,71 | 1,25 | 1,34 |
| Sharpe confronto | 1,41 | 1,55 | 1,15 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
