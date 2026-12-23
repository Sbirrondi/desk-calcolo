# Settori europei per momento, investiti solo se il mercato è largo
Famiglia: strategia · 22/12/2026 · Claude (cantiere di giorno, B-178) · Stato: scartata (BOCCIATA: Sharpe 0,18 contro 0,65 dei pesi uguali e 0,68 della rotazione senza filtro, drawdown −43%); il filtro dell'ampiezza su questa rotazione è chiuso

## In una riga
La rotazione dei settori europei già promossa, ma in liquidità quando meno di metà delle grandi azioni dell'Eurozona sta
sopra la propria media a 200 giorni.

## Cosa si dice online
Il filtro dell'ampiezza è diffuso tra chi segue le tendenze. Una ricerca pubblica recente
([Breadth-thrust ETF research](https://phuazz.github.io/breadth-thrust-etf/), dati simulati) lo misura: con le soglie
scelte sul campione aggiunge circa 0,05 di Sharpe e toglie 6,6 punti di drawdown, ma nelle finestre fuori campione
2024-2026 costa circa 0,13 di Sharpe. Gli autori lo chiamano un'assicurazione, non un vantaggio.

## L'idea
Stessi 12 ETF, stesse finestre e stessi costi di `2026-12-13-settori-europa-momento.md`. A ogni ribilancio mensile, se la
quota dei titoli sopra la media a 200 sedute è sopra il 50% si comprano i 3 settori migliori, altrimenti si resta in
liquidità (a tasso zero) fino al ribilancio dopo. La soglia del 50% viene dal compito ed è scritta prima della corsa: non si
provano altre soglie né altri panieri.

**Bias dichiarato:** il paniere sono 40 grandi azioni di oggi (le stesse di `2026-12-14-momento-azioni-eurozona.md`).
Quelle uscite dall'indice mancano, quindi l'ampiezza del passato risulta un po' più alta del vero e il filtro scatta un po'
meno spesso.

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE, "ampiezza:EUROZONA"]
regola: momento_ampiezza
parametri: {salto: 21, primi: 3, ribilancio: 21, soglia: 50}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Il confronto che conta è con la rotazione senza filtro (Sharpe 0,68, drawdown −33,2% nella corsa del 22/12). Il filtro
serve solo se lo Sharpe resta almeno pari e il drawdown migliora; se il drawdown migliora soltanto perché si è meno
investiti, non serve.

## Perché non funziona (controllo del 22/12)
- **I rimbalzi partono quando il mercato è stretto.** Dal 2008 i 12 settori a pesi uguali hanno reso in media il 12% annuo
  nelle sedute con meno di metà dei titoli sopra la media, il 6% nelle altre. Il filtro toglie proprio le prime.
- **Non è la data del ribilancio.** Spostando il ribilancio di 0, 4, 8, 12, 16 e 20 sedute, con finestra a 126 o a 252, la
  versione con il filtro ha lo Sharpe più basso in 12 casi su 12 (da 0,24 a 0,72 contro da 0,51 a 0,76). Lo 0,18 del
  verdetto è peggiore della media di questi casi, ma nessuno di loro batte la rotazione senza filtro. Prova informativa: nessuna di
  queste varianti è candidata.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,55 sotto quello del confronto (0,66) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 7,0% | 9,8% |
| Volatilità annua | 14,0% | 16,2% |
| Sharpe | 0,55 | 0,66 |
| Max drawdown | -19,9% | -36,9% |
| Trade | 116 | 1 |
| Esposizione | 78,1% | 100,0% |

Periodo fuori campione 2011-10-13 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,96 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,1 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (78,1% investito, resto in liquidità a tasso zero). Rendimento annuo 7,8%, Sharpe 0,66, max drawdown -30,0%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (78,1% investito, resto in liquidità a tasso zero). Rendimento annuo 8,2%, Sharpe 0,65, max drawdown -31,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,66 contro 0,55); pesi medi fissi della strategia (Sharpe 0,65 contro 0,55).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -1,1 punti contro il nucleo, drawdown -17,9% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2011-10-14 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 10,4% | 8,8% | 9,3% |
| Drawdown (settimanale) | -19,5% | -14,9% | -17,9% |
| Mese peggiore | -8,7% | -7,6% | -6,8% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in euro.

Universo EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE, ampiezza:EUROZONA (i simboli con ^ sono solo segnali); storia comune dal 2008-01-02. Esposizione lorda media 0,78, rotazione annua 5,88 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1815 | 1192 | 849 |
| Media netta per seduta (pb) | 3,75 | 1,56 | 3,82 |
| Sharpe strategia | 0,65 | 0,27 | 0,80 |
| Sharpe confronto | 0,51 | 0,64 | 0,91 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
