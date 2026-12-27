# Momento dei settori europei (STOXX Europe 600)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: promossa → paper trading (margine sottile: Sharpe 0,68 contro 0,65, drawdown -33% contro -37%; rendimenti in euro)

## In una riga
Ogni mese compra i 3 settori europei con il miglior rendimento degli ultimi 6-12 mesi (escluso l'ultimo mese).

## Cosa si dice online
Moskowitz e Grinblatt (1999) mostrano che gran parte del momento azionario è momento di settore; le rotazioni
settoriali europee per momento sono un prodotto standard (es. indici STOXX sector momentum). Il desk ha già provato
la rotazione dei settori USA (da rivedere) e dei paesi europei (da rivedere).

## L'idea
ETF iShares STOXX Europe 600 settoriali quotati a Xetra (in euro): banche, tecnologia, salute, risorse di base,
petrolio e gas, alimentari, beni industriali, utility, telecomunicazioni, auto, assicurazioni, beni per la casa.
Regola `momento_relativo`, primi 3, ribilancio mensile, costi 15 pb.

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE]
regola: momento_relativo
parametri: {salto: 21, primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Sharpe non vicino a quello dei 12 settori a pesi uguali o drawdown non migliore.



## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 4,0% l'anno dal 2011-10-14, con circa 18,3 ordini l'anno a 2,19 €. SPY tenuto fa 14,3%, SPY a pari rischio 15,1%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,39. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,74.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 10,7% | 9,8% |
| Volatilità annua | 17,3% | 16,2% |
| Sharpe | 0,67 | 0,66 |
| Max drawdown | -33,2% | -36,9% |
| Trade | 116 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-10-13 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 9,8%, Sharpe 0,66, max drawdown -36,9%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 10,2%, Sharpe 0,67, max drawdown -37,6%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,6 punti contro il nucleo, drawdown -21,4% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2011-10-14 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,4% | 8,8% | 9,8% |
| Drawdown (settimanale) | -19,5% | -14,9% | -21,4% |
| Mese peggiore | -8,7% | -7,6% | -9,9% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in euro.

Universo EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 1,00, rotazione annua 6,10 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1815 | 1192 | 849 |
| Media netta per seduta (pb) | 3,83 | 3,22 | 8,36 |
| Sharpe strategia | 0,66 | 0,47 | 0,94 |
| Sharpe confronto | 0,51 | 0,64 | 0,91 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-27, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"salto": 21, "primi": 3, "ribilancio": 21, "finestra": 252}`, Sharpe su tutta la storia 0,61.
- Parametri vicini (±25% gli interi, ±10% i decimali, 8 prove): Sharpe da 0,51 a 0,58.
- Sottoperiodi (strategia / confronto): 2008-2014 0,77 / 0,74; 2014-2021 0,29 / 0,40; 2021-2026 0,77 / 0,88.
- Costi doppi: Sharpe fuori campione 0,62 (con i costi normali 0,67).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 180,90 pb per unità scambiata (la scheda ne usa 15 pb, margine 12,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 385 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).
