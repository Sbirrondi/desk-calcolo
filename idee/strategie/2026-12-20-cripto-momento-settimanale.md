# Cripto: le due più forti della settimana, solo se salgono
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: fuori gara dal 21/12 (doppione di «tendenza cripto cinque», correlazione 0,82 tra le curve: in campionato resta la migliore della famiglia). Prima: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore: Sharpe 0,81 contro 0,69, ma drawdown -69% contro -70% e sotto la tendenza a 5 cripto già in gara, 0,88: la mia soglia dichiarata prima dell'esame non è passata)

## In una riga
Tra BTC, ETH, XRP, LTC e ADA, ogni settimana le due con il rendimento migliore a 1 o 4 settimane, solo se battono i
titoli di Stato brevi; altrimenti SHY. Orizzonte di giorni, non di mesi come la tendenza cripto già promossa.

## Perché questa idea
- La tendenza a 5 cripto (media 100) è promossa e in gara; BTC+ETH è rimasta «da rivedere» per 27 trade su 30. Invece
  di rifare la stessa regola, provo l'orizzonte breve, dove la letteratura trova l'effetto più forte: Liu e Tsyvinski
  (2021, Review of Financial Studies, «Risks and returns of cryptocurrency») trovano momento nei rendimenti da 1 a 4
  settimane; Liu, Tsyvinski e Wu (2022, Journal of Finance) un fattore momento nella sezione delle cripto.
- Più ribilanci = più trade, quindi la soglia dei 30 trade non è un problema; i costi sì (20 punti base per cambio).

## Regole
- Regola `momento_doppio`: ogni 5 sedute (i fine settimana delle cripto si sommano al lunedì), rendimento a `finestra`
  sedute; le 2 migliori con rendimento sopra quello di SHY prendono metà ciascuna, il resto in SHY.
- Varianti: `finestra` 5 e 20 (1 e 4 settimane). Taglia per il PM 1.000 €, stop scritto −30% dal valore d'ingresso (300 €).

```backtest
universo: [BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD, SHY]
regola: momento_doppio
parametri: {rifugio: SHY, primi: 2, salto: 0, ribilancio: 5}
prove:
  finestra: [5, 20]
direzione: long
costi_bps: 20
dal: 2017-11-10
```

## Cosa la smentirebbe
- Sharpe fuori campione sotto quello della tendenza a 5 cripto (0,88): non aggiunge nulla a ciò che è già in gara.
- Se la rotazione annua supera 30 volte il capitale, i costi veri di un exchange europeo (spesso 0,1-0,25% per lato)
  sono più alti di quelli simulati.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"rifugio": "SHY", "primi": 2, "salto": 0, "ribilancio": 5, "finestra": 20}`, Sharpe su tutta la storia 0,89.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da 0,62 a 0,93.
- Sottoperiodi (strategia / confronto): 2017-2020 0,98 / 0,67; 2020-2023 0,99 / 0,86; 2023-2026 0,69 / 0,18.
- Costi doppi: Sharpe fuori campione 0,62 (con i costi normali 0,81).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 70,66 pb per unità scambiata (la scheda ne usa 20 pb, margine 3,5 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,90 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** -2,7% l'anno dal 2019-09-06, con circa 125,3 ordini l'anno a 2,19 €. SPY tenuto fa 12,3%, SPY a pari rischio 25,4%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,04. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 1,07.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 36,9% | 26,1% |
| Volatilità annua | 66,5% | 58,7% |
| Sharpe | 0,80 | 0,69 |
| Max drawdown | -68,6% | -70,4% |
| Trade | 386 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2019-09-06 → 2026-12-22 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 20 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 9,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 26,1%, Sharpe 0,69, max drawdown -70,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 24,2%, Sharpe 0,71, max drawdown -59,9%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse +6,9 punti contro il nucleo, drawdown -28,2% contro -19,5% (nucleo) e -14,5% (nucleo con più Treasury).

| 2019-09-06 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,3% | 6,6% | 15,3% |
| Drawdown (settimanale) | -19,5% | -14,5% | -28,2% |
| Mese peggiore | -8,7% | -7,6% | -18,3% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo BTC-USD, ETH-USD, XRP-USD, LTC-USD, ADA-USD, SHY (i simboli con ^ sono solo segnali); storia comune dal 2017-11-10. Esposizione lorda media 1,00, rotazione annua 62,46 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 915 | 590 | 398 |
| Media netta per seduta (pb) | 34,79 | -2,38 | 24,46 |
| Sharpe strategia | 1,18 | -0,13 | 0,86 |
| Sharpe confronto | 1,25 | 0,16 | 0,08 |
| Esito sullo Sharpe | favorevole | debole | favorevole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
