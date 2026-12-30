# Settori USA a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 15° giro) · Stato: PROMOSSA → paper trading (Sharpe 0,74 contro 0,65 dei pesi uguali, drawdown -40,7% contro -52,5%; robustezza SOLIDA il 20/12: costi doppi 0,72, debole 2000-09)

## In una riga
Ogni mese i 3 settori SPDR con la volatilità più bassa degli ultimi 3 o 6 mesi, a pesi uguali.

## Cosa si dice online
- L'anomalia della bassa volatilità: i titoli meno volatili hanno reso quanto o più dei volatili con meno rischio
  (Baker, Bradley e Wurgler 2011, «Benchmarks as Limits to Arbitrage»; Frazzini e Pedersen 2014, «Betting Against
  Beta»). Sui settori l'effetto è più debole che sui titoli singoli, ma è la versione che si compra con 3 ETF.
- Rischio noto: la bassa volatilità è anche una scommessa sui tassi (utility e consumi di base soffrono quando i
  tassi salgono, come nel 2022).

## Regole
- Universo: XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB. Ogni 21 sedute: deviazione standard dei rendimenti
  giornalieri sulle ultime `finestra` sedute; i 3 più bassi prendono 1/3 ciascuno.
- Varianti: `finestra` 63 e 126. Costi 10 punti base per unità scambiata.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 10
dal: 2000-01-01
```

Il confronto del motore sono i 9 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Mi aspetto drawdown migliore e Sharpe simile: la soglia di il PM chiede entrambi
  (Sharpe almeno quello del confronto meno 0,1 e drawdown migliore).



## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 6,3% l'anno dal 2005-05-27, con circa 8,3 ordini l'anno a 2,19 €. SPY tenuto fa 10,2%, SPY a pari rischio 8,5%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,13. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,62.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,3% | 10,7% |
| Volatilità annua | 14,5% | 18,2% |
| Sharpe | 0,75 | 0,65 |
| Max drawdown | -40,7% | -52,5% |
| Trade | 64 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2005-05-26 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 10,7%, Sharpe 0,65, max drawdown -52,5%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 10,3%, Sharpe 0,73, max drawdown -42,7%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,0 punti contro il nucleo, drawdown -31,6% contro -31,2% (nucleo) e -20,8% (nucleo con più Treasury).

| 2005-05-27 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,0% | 7,1% | 8,0% |
| Drawdown (settimanale) | -31,2% | -20,8% | -31,6% |
| Mese peggiore | -8,7% | -7,6% | -9,1% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 1,00, rotazione annua 2,78 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2590 | 1462 | 1376 |
| Media netta per seduta (pb) | 4,03 | 5,19 | 3,91 |
| Sharpe strategia | 1,01 | 1,02 | 0,46 |
| Sharpe confronto | 0,90 | 0,86 | 0,46 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"primi": 3, "ribilancio": 21, "finestra": 126}`, Sharpe su tutta la storia 0,60.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,53 a 0,63.
- Sottoperiodi (strategia / confronto): 2000-2009 -0,02 / 0,13; 2009-2018 1,25 / 1,05; 2018-2026 0,76 / 0,73.
- Costi doppi: Sharpe fuori campione 0,73 (con i costi normali 0,75).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 360,85 pb per unità scambiata (la scheda ne usa 10 pb, margine 36,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 1,00 (informativo: il verdetto usa i tentativi del file).
