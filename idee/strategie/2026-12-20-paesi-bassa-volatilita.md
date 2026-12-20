# Paesi sviluppati a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 16° giro) · Stato: da rivedere (Sharpe 0,44 contro 0,51 dei pesi uguali, sotto la soglia di 0,50; drawdown come il confronto: tra paesi l'effetto non c'è)

## In una riga
I 3 mercati azionari nazionali (ETF iShares MSCI) meno volatili degli ultimi 3 o 6 mesi, a pesi uguali, ogni mese.

## Perché
- Seconda prova fuori campione della regola dei settori USA, su un universo diverso: paesi invece di settori.
  La rotazione per momento sugli stessi paesi europei (13/12) è rimasta da rivedere; qui la scelta è per rischio.
- Rischio dichiarato: tra paesi la bassa volatilità sceglie spesso Svizzera e Giappone (valute rifugio), quindi è
  anche una scommessa sulle valute. Il motore misura in dollari.

## Regole
- Universo: EWG, EWU, EWQ, EWI, EWP, EWN, EWL, EWD, EWJ, EWA, EWC, EWH. Ogni 21 sedute: i 3 con la volatilità più
  bassa sulle ultime `finestra` sedute.
- Varianti: `finestra` 63 e 126. Costi 10 punti base.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [EWG, EWU, EWQ, EWI, EWP, EWN, EWL, EWD, EWJ, EWA, EWC, EWH]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 10
dal: 1997-01-01
```

Il confronto del motore sono i 12 paesi a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, oppure promossa solo nel blocco 2008-2012 (crisi del debito europeo).

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,44 sotto 0,50.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 6,5% | 8,9% |
| Volatilità annua | 18,1% | 21,2% |
| Sharpe | 0,44 | 0,51 |
| Max drawdown | -60,7% | -61,0% |
| Trade | 174 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2002-12-30 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 2 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 29,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 8,9%, Sharpe 0,51, max drawdown -61,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo EWG, EWU, EWQ, EWI, EWP, EWN, EWL, EWD, EWJ, EWA, EWC, EWH (i simboli con ^ sono solo segnali); storia comune dal 1997-01-02. Esposizione lorda media 1,00, rotazione annua 5,70 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 3023 | 1573 | 1436 |
| Media netta per seduta (pb) | 3,15 | 5,75 | 0,26 |
| Sharpe strategia | 0,61 | 0,98 | 0,02 |
| Sharpe confronto | 0,63 | 0,89 | 0,24 |
| Esito sullo Sharpe | favorevole | favorevole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
