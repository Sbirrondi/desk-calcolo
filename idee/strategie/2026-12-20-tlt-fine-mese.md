# Titoli di Stato lunghi negli ultimi giorni del mese
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: da rivedere (promossa dal motore: Sharpe 0,56 contro 0,16, drawdown -12,8% contro -48,4%; retrocessa il 20/12 perché fragile alla robustezza: con i costi doppi lo Sharpe fuori campione scende a 0,33, e con 1.000 € le commissioni vere sono più dei 5 punti base simulati)

## In una riga
TLT (Treasury oltre 20 anni) solo negli ultimi 3 o 5 giorni di borsa di ogni mese; il resto del tempo liquidità al T-bill.
Orizzonte di giorni, mercato obbligazionario: una gamba nuova e poco correlata alle promosse.

## Cosa si dice online
- Hartley e Schwarz, «Predictable End-of-Month Treasury Returns» (Wharton, Rodney White Center,
  [working paper](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/12/17-19.Schwarz.pdf)): i
  Treasury rendono in media di più negli ultimi giorni del mese. Spiegazione: a fine mese gli indici obbligazionari
  allungano la duration (titoli nuovi entrano) e i fondi che li replicano devono comprare titoli lunghi, in anticipo e
  in modo prevedibile.
- La New York Fed descrive la stessa pressione dal lato della liquidità ([Liberty Street Economics, 9/2024](https://libertystreeteconomics.newyorkfed.org/2024/09/end-of-month-liquidity-in-the-treasury-market/));
  CXO Advisory ne ha una verifica indipendente ([term premium end-of-month](https://www.cxoadvisory.com/bonds/term-premium-end-of-month-effect/)).
- Rischio dichiarato: un effetto pubblicato e facile da sfruttare tende a ridursi dopo la pubblicazione (McLean e
  Pontiff 2016). Il fuori campione del motore parte dal 2009 circa e copre l'epoca dopo lo studio solo in parte.

## Regole
- Regola `svolta_mese`: lungo TLT dalla chiusura che precede gli ultimi `prima` giorni del mese fino all'ultima seduta del
  mese; fuori dal primo giorno del mese (`dopo` 0). Il calendario è noto in anticipo.
- Varianti: `prima` 3 e 5. Costi 5 punti base per cambio (TLT è liquidissimo), liquidità al T-bill `fred:DTB3`.
- Taglia per il PM: 1.000 € di TLT, stop scritto −5% sul singolo mese (50 €).

```backtest
universo: [TLT]
regola: svolta_mese
parametri: {dopo: 0}
prove:
  prima: [3, 5]
direzione: long
costi_bps: 5
liquidita: fred:DTB3
dal: 2003-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure Sharpe dell'ultimo blocco (2023-26) sotto zero: l'effetto c'era ma è sparito.


## Robustezza (2026-12-20, `desk robustezza`)

**Esito: FRAGILE** · con i costi doppi lo Sharpe fuori campione è 0,33

- Parametri della scelta finale: `{"dopo": 0, "prima": 3}`, Sharpe su tutta la storia 0,51.
- Parametri vicini (±25% gli interi, ±10% i decimali, 2 prove): Sharpe da 0,41 a 0,54.
- Sottoperiodi (strategia / confronto): 2003-2010 0,55 / 0,32; 2010-2018 0,77 / 0,49; 2018-2026 0,24 / -0,23.
- Costi doppi: Sharpe fuori campione 0,33 (con i costi normali 0,56).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 22,83 pb per unità scambiata (la scheda ne usa 5 pb, margine 4,6 volte); parametri scelti fissi, tasso fred:DTB3, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 226 tentativi di tutto il desk: 0,95 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -0,6% l'anno dal 2007-10-19, con circa 24,2 ordini l'anno a 2,19 €. SPY tenuto fa 10,7%, SPY a pari rischio 5,9%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,08. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,66.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 4,3% | 2,7% |
| Volatilità annua | 5,4% | 15,2% |
| Sharpe | 0,54 | 0,15 |
| Max drawdown | -12,8% | -48,4% |
| Trade | 232 | 1 |
| Esposizione | 14,5% | 100,0% |

Periodo fuori campione 2007-10-17 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio. Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 23,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (14,5% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 1,8%, Sharpe 0,15, max drawdown -6,7%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (14,5% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 1,8%, Sharpe 0,15, max drawdown -6,7%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,0 punti contro il nucleo, drawdown -21,3% contro -27,9% (nucleo) e -17,6% (nucleo con più Treasury).

| 2007-10-19 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,7% | 7,7% | 7,7% |
| Drawdown (settimanale) | -27,9% | -17,6% | -21,3% |
| Mese peggiore | -8,7% | -7,6% | -8,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo TLT (i simboli con ^ sono solo segnali); storia comune dal 2003-01-02. Esposizione lorda media 0,14, rotazione annua 24,18 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2258 | 1292 | 1276 |
| Media netta per seduta (pb) | 1,64 | 1,74 | 1,87 |
| Sharpe strategia | 0,58 | 0,55 | 0,50 |
| Sharpe confronto | 0,22 | 0,03 | 0,17 |
| Esito sullo Sharpe | favorevole | favorevole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
