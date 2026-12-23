# Treasury per scadenza: momento con il filtro della curva
Famiglia: strategia · 22/12/2026 · Claude (cantiere giorno, B-175) · Stato: scartata (BOCCIATA: Sharpe 0,25 contro 0,34 dei pesi uguali, drawdown −33% contro −24%); la scelta della scadenza sui Treasury è chiusa, seconda prova negativa

## In una riga
Tra quattro scadenze di Treasury (SHY, IEI, IEF, TLT) si tiene quella col momento migliore a 12 mesi, ma solo se il
decennale rende più del trimestrale; a curva invertita tutto in SHY.

## Perché
- Momento tra titoli di Stato: Asness, Moskowitz e Pedersen 2013, «Value and Momentum Everywhere».
- Carry: Koijen, Moskowitz, Pedersen e Vrugt 2018, «Carry»: allungare la scadenza paga quando la curva è inclinata in su.
- Diversa da quelle già provate: il momento assoluto TLT/SHY (20/12, bocciata) sceglieva tra due scadenze e non guardava la
  curva. È parente stretta, quindi parto con poche aspettative.

## Regole, scritte prima della prova
- Ogni 21 sedute: rendimento da 252 a 21 sedute fa per ogni ETF, tutto sul migliore. Se il rendimento a 10 anni (`^TNX`) non
  supera quello a 3 mesi (`^IRX`), tutto in SHY.
- Nessuna variante: parametri standard della letteratura. Costi 5 punti base per cambio.
- Limite noto: `^IRX` è un tasso di sconto, un po' sotto il rendimento vero, quindi il filtro scatta con qualche centesimo di ritardo.

```backtest
universo: [SHY, IEI, IEF, TLT, ^TNX, ^IRX]
regola: momento_curva
parametri: {finestra: 252, salto: 21, primi: 1, rifugio: SHY, ribilancio: 21}
direzione: long
costi_bps: 5
dal: 2007-01-01
```

Il confronto del motore sono i quattro ETF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. In quel caso la scelta della scadenza sui Treasury si chiude: è la seconda prova.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,25 sotto 0,50; Sharpe deflazionato 0,84 sotto 0,95 (può essere fortuna); drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,0% | 1,9% |
| Volatilità annua | 10,3% | 6,3% |
| Sharpe | 0,25 | 0,34 |
| Max drawdown | -33,2% | -23,7% |
| Trade | 43 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-01-04 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,84 su 1 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,9%, Sharpe 0,34, max drawdown -23,7%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,9%, Sharpe 0,30, max drawdown -27,2%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,34 contro 0,25); pesi medi fissi della strategia (Sharpe 0,30 contro 0,25).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,7 punti contro il nucleo, drawdown -15,8% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2011-01-07 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,7% | 8,2% | 7,9% |
| Drawdown (settimanale) | -19,5% | -14,9% | -15,8% |
| Mese peggiore | -8,7% | -7,6% | -7,0% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo SHY, IEI, IEF, TLT, ^TNX, ^IRX (i simboli con ^ sono solo segnali); storia comune dal 2007-01-11. Esposizione lorda media 1,00, rotazione annua 5,27 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1942 | 1191 | 883 |
| Media netta per seduta (pb) | 1,14 | 1,48 | 0,06 |
| Sharpe strategia | 0,37 | 0,34 | 0,01 |
| Sharpe confronto | 0,51 | 0,31 | 0,12 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
