# Vendita sistematica di put sullo S&P 500 solo in contango
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (retrocessa il 13/12 dalla lega delle promosse: fragile al controllo di robustezza, secondo terzo della storia 2013-2020 con Sharpe 0,11, sensibile alla soglia d'uscita; resta in gara nella lega di prova con la stessa storia)

## In una riga
Vendere ogni mese put at-the-money sullo S&P 500 (indice CBOE PutWrite, ^PUT), ma solo quando la curva del VIX è in
contango (VIX sotto VIX a 3 mesi); in backwardation stare in liquidità.

## Cosa si dice online
- La vendita sistematica di put incassa il premio per il rischio di volatilità: l'indice PUT dal 1986 ha reso quasi
  come lo S&P 500 con volatilità più bassa (studi CBOE e Wilshire). Ricerca recente (es. [arXiv 2508.16598](https://arxiv.org/html/2508.16598v1),
  agosto 2025) studia la taglia con Kelly e con il VIX.
- Il rischio sono i crolli rapidi (2008, febbraio 2018, marzo 2020): il filtro della struttura a termine dovrebbe
  togliere l'esposizione quando lo stress è già iniziato, non prima.

## L'idea
^PUT come proxy di ricerca (non si compra: per il PM sarebbe vendere put SPY o XSP mensili, con 1.000 € solo su XSP,
il mini-S&P di Cboe, o con un put spread). Entra con VIX/VIX3M sotto 0,90 o 0,95, esce sopra 1. Confronto: ^PUT
sempre investito.

```backtest
universo: ["^PUT", "^VIX", "^VIX3M"]
negoziabili: ["^PUT"]
regola: struttura_vix
parametri: {uscita: 1.0}
prove:
  soglia: [0.90, 0.95]
direzione: long
costi_bps: 10
dal: 2007-01-01
```

## Cosa la smentirebbe
Drawdown non migliore di ^PUT sempre investito, o Sharpe più basso di oltre 0,1.

## Robustezza (2026-12-13, `desk robustezza`)

**Esito: FRAGILE** · un parametro vicino scende a Sharpe -0,79 (scelta 0,55)

- Parametri della scelta finale: `{"uscita": 1.0, "soglia": 0.95}`, Sharpe su tutta la storia 0,55.
- Parametri vicini (±25% gli interi, ±10% i decimali, 4 prove): Sharpe da -0,79 a 0,81.
- Sottoperiodi (strategia / confronto): 2007-2013 0,41 / 0,38; 2013-2020 0,11 / 0,26; 2020-2026 1,04 / 1,18.
- Costi doppi: Sharpe fuori campione 0,47 (con i costi normali 0,59).
- Sharpe deflazionato contando i 174 tentativi di tutto il desk: 0,00 (informativo: il verdetto usa i tentativi del file).


## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 2,1% l'anno dal 2010-12-31, con circa 9,0 ordini l'anno a 2,19 €. SPY tenuto fa 13,2%, SPY a pari rischio 7,6%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,4. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,72.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 4,1% | 8,0% |
| Volatilità annua | 7,2% | 16,3% |
| Sharpe | 0,59 | 0,56 |
| Max drawdown | -17,3% | -30,0% |
| Trade | 72 | 1 |
| Esposizione | 87,6% | 100,0% |

Periodo fuori campione 2010-12-29 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 20 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (87,6% investito, resto in liquidità a tasso zero). Rendimento annuo 7,2%, Sharpe 0,56, max drawdown -26,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (87,6% investito, resto in liquidità a tasso zero). Rendimento annuo 7,2%, Sharpe 0,56, max drawdown -26,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,3 punti contro il nucleo, drawdown -15,9% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2010-12-31 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,8% | 8,4% | 8,5% |
| Drawdown (settimanale) | -19,5% | -14,9% | -15,9% |
| Mese peggiore | -8,7% | -7,6% | -7,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in dollari, convertiti in euro.

Universo ^PUT, ^VIX, ^VIX3M (i simboli con ^ sono solo segnali); storia comune dal 2007-01-03. Esposizione lorda media 0,88, rotazione annua 8,89 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Indici usati come investibili (proxy di ricerca, non comprabili così): ^PUT. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1948 | 1191 | 884 |
| Media netta per seduta (pb) | 1,85 | 1,74 | 1,32 |
| Sharpe strategia | 0,75 | 0,58 | 0,38 |
| Sharpe confronto | 0,83 | 0,99 | 0,42 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
