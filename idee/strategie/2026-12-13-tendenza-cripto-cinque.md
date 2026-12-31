# Cinque cripto solo sopra la media di lungo periodo
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: promossa (Sharpe 0,88 contro 0,68, drawdown -55% contro -78%, 82 trade; ultimo blocco 2025-26 negativo, -0,39) → paper trading

## In una riga
La tendenza cripto (da rivedere con BTC+ETH per soli 27 trade) estesa a BTC, ETH, XRP, LTC e ADA, per avere più
trade e meno dipendenza da due monete.

## Cosa si dice online
Liu e Tsyvinski (RFS 2021) trovano il momento nel mercato cripto in generale, non solo su Bitcoin. Rischio: le
monete minori hanno code peggiori e liquidità più bassa (costi messi a 30 pb).

## L'idea
Ogni moneta lunga sopra la sua media a 50, 100 o 200 giorni, pesi 1/volatilità, ribilancio settimanale.

```backtest
universo: [BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  media: [50, 100, 200]
direzione: long
costi_bps: 30
dal: 2017-11-10
```

## Cosa la smentirebbe
Sharpe non migliore della versione a due monete o drawdown oltre il 70%.


## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"vol_finestra": 60, "ribilancio": 5, "media": 100}`, Sharpe su tutta la storia 0,85.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,75 a 0,84.
- Sottoperiodi (strategia / confronto): 2018-2021 1,34 / 0,99; 2021-2024 0,64 / 0,36; 2024-2026 0,44 / 0,25.
- Costi doppi: Sharpe fuori campione 0,82 (con i costi normali 0,86).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 452,28 pb per unità scambiata (la scheda ne usa 30 pb, margine 15,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 0,98 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 19,4% l'anno dal 2019-09-06, con circa 22,5 ordini l'anno a 2,19 €. SPY tenuto fa 12,3%, SPY a pari rischio 24,8%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,08. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,07.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Controllo del 30/12/2026: monete scelte senza il senno di poi

**NON REPLICARE.** L'elenco di questa scheda è scelto oggi: BTC, ETH, XRP, LTC e ADA. Con le cinque monete più scambiate di ogni mese, conosciute allora, e costi di 50 pb per lato:
- dal 6/9/2019 lo Sharpe scende da 0,90 a 0,49 e il calo massimo passa da −45% a −67%;
- dal 2022 lo Sharpe è −0,06, con −7,7% l'anno (con le monete della scheda 0,07 e −3,2%).

La regola limita i cali rispetto a tenere, ma dal 2022 non guadagna. La simulazione continua con le sue soglie. Calcolo: `calcoli/2026-12-30-tendenza-cripto/`, nota
`analisi/claude/2026-12-30-tendenza-cripto-verdetto.md`.

## Backtest (2026-12-31, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 34,4% | 26,0% |
| Volatilità annua | 47,6% | 70,3% |
| Sharpe | 0,86 | 0,69 |
| Max drawdown | -55,0% | -77,8% |
| Trade | 82 | 1 |
| Esposizione | 68,1% | 100,0% |

Periodo fuori campione 2019-09-09 → 2026-12-30 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 3 tentativi. Costi 30 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 9,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (47,0% investito, resto in liquidità a tasso zero). Rendimento annuo 18,8%, Sharpe 0,69, max drawdown -46,9%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (47,0% investito, resto in liquidità a tasso zero). Rendimento annuo 18,8%, Sharpe 0,71, max drawdown -46,2%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse +5,0 punti contro il nucleo, drawdown -28,0% contro -19,5% (nucleo) e -14,5% (nucleo con più Treasury).

| 2019-09-13 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,4% | 6,7% | 13,3% |
| Drawdown (settimanale) | -19,5% | -14,5% | -28,0% |
| Mese peggiore | -8,7% | -7,6% | -15,3% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD (i simboli con ^ sono solo segnali); storia comune dal 2017-11-10. Esposizione lorda media 0,47, rotazione annua 6,98 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 915 | 590 | 403 |
| Media netta per seduta (pb) | 29,25 | 10,69 | -4,90 |
| Sharpe strategia | 1,25 | 0,81 | -0,36 |
| Sharpe confronto | 1,24 | 0,16 | 0,09 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-31, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
