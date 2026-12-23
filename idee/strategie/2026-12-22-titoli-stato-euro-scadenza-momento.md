# Titoli di Stato in euro per scadenza: momento relativo
Famiglia: strategia · 22/12/2026 · Claude (cantiere giorno, B-175) · Stato: da rivedere (0,41 contro 0,30 dei pesi uguali, drawdown −18% contro −25%, sotto la soglia di 0,50), fuori gara: la stessa idea sui Treasury è bocciata

## In una riga
Tra tre scadenze di titoli di Stato dell'area euro (1-3, 7-10 e 15-30 anni) si tiene quella col momento migliore a 12 mesi.

## Perché
- Stessa idea della scheda sui Treasury, in euro e con ETF UCITS che il PM può comprare da un conto UE.
- Il filtro della curva qui manca: il desk non ha una serie gratuita e lunga dei tassi euro nel motore di backtest. È quindi una
  prova del solo momento, e non conferma né smentisce la parte sulla curva.

## Regole, scritte prima della prova
- Ogni 21 sedute: rendimento da 252 a 21 sedute fa, tutto sulla scadenza migliore. Nessuna variante.
- Costi 10 punti base per cambio: gli spread su Amsterdam sono più larghi di quelli USA.

```backtest
universo: [IBGS.AS, IBGM.AS, IBGL.AS]
regola: momento_relativo
parametri: {finestra: 252, salto: 21, primi: 1, ribilancio: 21}
direzione: long
costi_bps: 10
dal: 2007-01-01
```

Il confronto del motore sono i tre ETF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,41 sotto 0,50; Sharpe deflazionato 0,95 sotto 0,95 (può essere fortuna).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,7% | 1,5% |
| Volatilità annua | 7,0% | 5,6% |
| Sharpe | 0,41 | 0,30 |
| Max drawdown | -17,7% | -25,0% |
| Trade | 43 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-10-14 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,95 su 1 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,5%, Sharpe 0,30, max drawdown -25,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,5%, Sharpe 0,27, max drawdown -29,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,9 punti contro il nucleo, drawdown -16,4% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2011-10-14 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,4% | 8,8% | 8,5% |
| Drawdown (settimanale) | -19,5% | -14,9% | -16,4% |
| Mese peggiore | -8,7% | -7,6% | -7,6% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in euro.

Universo IBGS.AS, IBGM.AS, IBGL.AS (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 1,00, rotazione annua 5,45 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1832 | 1200 | 854 |
| Media netta per seduta (pb) | 0,53 | 2,23 | 0,92 |
| Sharpe strategia | 0,22 | 0,79 | 0,27 |
| Sharpe confronto | 0,56 | 0,10 | 0,17 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
