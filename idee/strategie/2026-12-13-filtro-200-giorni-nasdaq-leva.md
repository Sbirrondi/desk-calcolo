# Nasdaq 100 a leva 3x solo sopra la media a 200 giorni
Famiglia: strategia · 13/12/2026 · Claude (ricerca) · Stato: in prova (promossa dal motore, verso il paper trading)

## In una riga
Tenere un ETF a leva 3x sul Nasdaq 100 solo quando chiude sopra la sua media a 200 giorni, altrimenti liquidità: nella
prima prova rende quasi come tenerlo sempre ma con il drawdown massimo che scende da -82% a -48%.

## Cosa si dice online
- La regola della media a 200 giorni è vecchia (Faber, *A Quantitative Approach to Tactical Asset Allocation*, 2007)
  e sugli indici semplici di solito toglie rendimento in cambio di drawdown più piccoli. Sugli ETF a leva giornaliera
  l'argomento è più forte: la perdita da volatilità (volatility decay) si concentra nelle fasi di ribasso volatile, che
  sono quelle in cui la regola è fuori. È un tema molto discusso nei forum (r/LETFs, «leverage for the long run» di
  Michael Gayed e Charles Bilello, 2016).
- Oggi la folla sui forum è divisa tra chi «compra il calo» del Nasdaq a leva e chi è uscito: il TQQQ ha perso il 18%
  negli ultimi 12 mesi con un drawdown del 53% (calcolo del desk).

## L'idea
- **Universo:** TQQQ (Nasdaq 100 3x giornaliero). Per un investitore europeo al dettaglio gli ETF a leva USA non sono
  acquistabili (manca il KID): l'equivalente UCITS è un ETP 3x sul Nasdaq 100 quotato a Milano o Londra, da scegliere
  con il PM.
- **Segnale:** chiusura sopra la media semplice a 200 giorni → lungo dalla seduta successiva; chiusura sotto → liquidità
  dalla seduta successiva. Nessun altro parametro.
- **Taglia:** 1.000 € fissi, nessuna leva aggiuntiva. **Costi:** 10 punti base per cambio.
- **Ipotesi economica:** i ribassi lunghi del Nasdaq arrivano con volatilità alta, dove la leva giornaliera distrugge
  capitale; stare fuori in quelle fasi conta più dei rimbalzi persi.
- **Stato di oggi (11/12/2026):** TQQQ 45,92 contro una media a 200 giorni di 65,57 → **fuori**. Il segnale di
  rientro è lontano (+43%).

## Prima prova (Claude, 13/12/2026, prezzi Fiscal.ai senza dividendi, entrata e uscita all'apertura dopo il segnale, 5 pb per lato)

| TQQQ dal 2011 | Rend. annuo | Sharpe | Max drawdown | Cambi |
|---|---:|---:|---:|---:|
| Compra e tieni | 34,5% | 0,79 | -82% | 1 |
| Media 100 | 9,3% | 0,42 | -53% | 105 |
| Media 150 | 17,3% | 0,59 | -62% | 74 |
| **Media 200** | **29,9%** | **0,82** | **-48%** | 46 |
| Media 250 | 28,5% | 0,79 | -53% | 42 |

- Tenuta nelle due metà del periodo (media 200): Sharpe 0,77 e 0,86 contro 0,88 e 0,74 del compra e tieni.
- Sullo S&P 500 semplice (VOO) la stessa regola toglie rendimento (7,6% contro 12,3% annuo) per un drawdown da -34% a
  -23%: il vantaggio esiste solo con la leva, come dice l'ipotesi.
- Sensibile alla lunghezza: con 100 e 150 giorni va molto peggio (troppi falsi segnali). È il punto debole: va
  confermato dal motore con la walk-forward e lo Sharpe deflazionato.
- **Scartata nella stessa sessione:** RSI(2) sotto 10 con filtro a 200 giorni (Connors), uscita sopra 70 o dopo 10
  giorni, eseguita all'apertura successiva: su VOO 1,9% annuo contro 11,8% del compra e tieni; walk-forward annuale
  2016-2026 Sharpe 0,57 contro 0,73. Il vantaggio storico del ritorno alla media a 2 giorni non sopravvive
  all'esecuzione all'apertura e ai costi.

```backtest
ticker: TQQQ
regola: sopra_media
parametri: {finestra: 200}
prove:
  finestra: [150, 200, 250]
direzione: long
costi_bps: 10
dal: 2010-03-01
```

## Cosa la smentirebbe
Verdetto del motore diverso da PROMOSSA, oppure un vantaggio che dipende solo dal 2022 (l'anno in cui il TQQQ ha perso
quasi l'80%).



## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 24,3% l'anno dal 2013-07-12, con circa 5,1 ordini l'anno a 2,19 €. SPY tenuto fa 13,0%, SPY a pari rischio 29,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,05. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,79.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Compra e tieni |
|---|---:|---:|
| Rendimento annuo | 33,5% | 37,9% |
| Volatilità annua | 44,6% | 63,3% |
| Sharpe | 0,87 | 0,83 |
| Max drawdown | -50,2% | -81,7% |
| Trade | 34 | 1 |
| Esposizione | 78,3% | 100,0% |

Periodo fuori campione 2013-07-10 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 3 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 16,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Compra e tieni a pari esposizione (78,3% investito, resto in liquidità a tasso zero). Rendimento annuo 33,2%, Sharpe 0,83, max drawdown -71,2%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse +3,7 punti contro il nucleo, drawdown -25,7% contro -19,5% (nucleo) e -14,8% (nucleo con più Treasury).

| 2013-07-12 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,6% | 8,1% | 13,3% |
| Drawdown (settimanale) | -19,5% | -14,8% | -25,7% |
| Mese peggiore | -8,7% | -7,6% | -11,0% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1528 | 1095 | 762 |
| Media netta per seduta (pb) | 18,05 | 12,67 | 14,32 |
| Sharpe strategia | 0,98 | 0,64 | 1,14 |
| Sharpe confronto | 1,07 | 0,52 | 0,96 |
| Esito sullo Sharpe | favorevole | favorevole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"finestra": 200}`, Sharpe su tutta la storia 0,77.
- Parametri vicini (±25% gli interi, ±10% i decimali, 2 prove): Sharpe da 0,71 a 0,71.
- Sottoperiodi (strategia / confronto): 2010-2016 0,61 / 0,90; 2016-2021 1,06 / 1,13; 2021-2026 0,60 / 0,49.
- Costi doppi: Sharpe fuori campione 0,86 (con i costi normali 0,87).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 574,30 pb per unità scambiata (la scheda ne usa 10 pb, margine 57,4 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 1,00 (informativo: il verdetto usa i tentativi del file).
