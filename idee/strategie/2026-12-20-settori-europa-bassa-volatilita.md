# Settori europei a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 16° giro) · Stato: PROMOSSA → paper trading (Sharpe 0,71 contro 0,65 dei pesi uguali, drawdown -27,6% contro -36,9%; conferma fuori campione della bassa volatilità USA; robustezza SOLIDA il 20/12, costi doppi 0,67, più debole del confronto 2020-26)

## In una riga
La stessa regola dei settori USA a bassa volatilità (promossa e solida il 20/12), provata sui 12 settori STOXX Europe
600 quotati a Xetra: i 3 meno volatili, pesi uguali, ogni mese.

## Perché
- È la prova fuori campione più onesta della promossa del 15° giro: stessa regola, stessi parametri candidati, un altro
  mercato. Se l'anomalia è vera (Baker, Bradley e Wurgler 2011; Blitz e van Vliet 2007 la trovano anche in Europa)
  deve reggere qui; se è un caso dei settori USA, qui cade.
- Per il PM conta di più: sono ETF in euro, comprabili senza rischio di cambio.

## Regole
- Universo: EXV1, EXV3, EXV4, EXV6, EXH1, EXH3, EXH4, EXH9, EXV2, EXV5, EXH5, EXH7 (Xetra, iShares STOXX Europe 600
  settoriali). Ogni 21 sedute: i 3 con la deviazione standard dei rendimenti più bassa sulle ultime `finestra` sedute.
- Varianti: `finestra` 63 e 126 (le stesse dei settori USA). Costi 15 punti base, come per gli altri ETF europei.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 15
```

Il confronto del motore sono i 12 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: allora la promossa USA va tenuta con più cautela (possibile caso di un solo mercato).



## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 4,2% l'anno dal 2011-10-14, con circa 11,6 ordini l'anno a 2,19 €. SPY tenuto fa 14,3%, SPY a pari rischio 12,0%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,34. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,74.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,2% | 9,8% |
| Volatilità annua | 13,5% | 16,2% |
| Sharpe | 0,72 | 0,66 |
| Max drawdown | -27,6% | -36,9% |
| Trade | 72 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-10-13 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 9,8%, Sharpe 0,66, max drawdown -36,9%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, senza costo di finanziamento). Rendimento annuo 8,6%, Sharpe 0,68, max drawdown -30,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,8 punti contro il nucleo, drawdown -19,9% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2011-10-14 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,4% | 8,8% | 9,6% |
| Drawdown (settimanale) | -19,5% | -14,9% | -19,9% |
| Mese peggiore | -8,7% | -7,6% | -9,1% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in euro.

Universo EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 1,00, rotazione annua 3,86 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1815 | 1192 | 849 |
| Media netta per seduta (pb) | 2,70 | 2,99 | 7,54 |
| Sharpe strategia | 0,65 | 0,56 | 1,03 |
| Sharpe confronto | 0,51 | 0,64 | 0,91 |
| Esito sullo Sharpe | favorevole | favorevole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"primi": 3, "ribilancio": 21, "finestra": 126}`, Sharpe su tutta la storia 0,60.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,56 a 0,65.
- Sottoperiodi (strategia / confronto): 2008-2014 0,63 / 0,37; 2014-2020 0,37 / 0,23; 2020-2026 0,88 / 1,07.
- Costi doppi: Sharpe fuori campione 0,68 (con i costi normali 0,72).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 241,66 pb per unità scambiata (la scheda ne usa 15 pb, margine 16,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).
