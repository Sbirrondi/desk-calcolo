# Rotazione dei fattori USA: momento tra momentum, qualità, bassa volatilità, valore e taglia
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: BOCCIATA (23/12: fuori campione dal 4/2016 Sharpe 0,54 contro 0,79 dei fattori a pesi uguali, 8,8% l'anno contro 14,5% di SPY tenuto, drawdown −35% contro −34%; col 20% del conto toglie 0,4 punti al nucleo dopo le tasse. Non batte l'S&P 500: famiglia chiusa)

## In una riga
Ogni mese si tengono i fattori azionari USA (uno o due) che hanno reso di più negli ultimi 6 o 12 mesi, saltando l'ultimo
mese. Si cerca se, affiancata al nucleo 70/30, aggiunge rendimento dopo tasse e costi.

## Perché
- Momento dei fattori: Ehsani e Linnainmaa 2022, «Factor Momentum and the Momentum Factor» (Journal of Finance): i fattori
  che hanno reso nell'ultimo anno tendono a continuare.
- Famiglia mai provata dal desk: le prove sui settori e sui paesi ruotano per industria o per mercato, non per stile.
- Limite noto: sono tutte azioni USA, molto correlate col nucleo; può aggiungere rendimento, non difesa.

## Regole, scritte prima della prova (23/12/2026)
- Universo: MTUM, QUAL, USMV, VLUE, SIZE (iShares MSCI USA, dal 2013).
- Ogni 21 sedute: rendimento da t−finestra a t−21; tutto, a pesi uguali, sui `primi` migliori.
- Varianti dichiarate (4): finestra 126 o 252; primi 1 o 2.
- Costi 40 punti base per unità scambiata: la commissione minima di un ordine a scaglioni su Xetra pesa così su una
  quota di poche centinaia di euro.
- Strumento UE: gli ETF iShares MSCI USA Momentum, Quality, Minimum Volatility, Value e Size Factor UCITS (Xetra, EUR).
- Promossa solo se passa la regola del motore (Sharpe ≥ confronto −0,10 e drawdown migliore) **e** la regola del nucleo
  (config/contributo_nucleo.yaml: col 20% del conto aggiunge ≥ 0,30 punti l'anno dopo le tasse con drawdown non peggiore di
  1 punto, oppure toglie ≥ 1 punto di drawdown rispetto al nucleo con il 20% di Treasury in più).

```backtest
universo: [MTUM, QUAL, USMV, VLUE, SIZE]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21}
prove:
  finestra: [126, 252]
  primi: [1, 2]
direzione: long
costi_bps: 40
dal: 2013-08-01
```

Il confronto del motore sono i cinque fattori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o nessun contributo al nucleo dopo le tasse.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe deflazionato 0,94 sotto 0,95 (può essere fortuna); Sharpe 0,55 sotto quello del confronto (0,79) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,9% | 12,9% |
| Volatilità annua | 18,8% | 17,3% |
| Sharpe | 0,55 | 0,79 |
| Max drawdown | -34,9% | -35,8% |
| Trade | 50 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2016-04-05 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,94 su 4 tentativi. Costi 40 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 12,9%, Sharpe 0,79, max drawdown -35,8%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 13,0%, Sharpe 0,79, max drawdown -35,1%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,79 contro 0,55); pesi medi fissi della strategia (Sharpe 0,79 contro 0,55).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -0,4 punti contro il nucleo, drawdown -21,9% contro -19,5% (nucleo) e -14,7% (nucleo con più Treasury).

| 2016-04-08 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 8,8% | 7,1% | 8,4% |
| Drawdown (settimanale) | -19,5% | -14,7% | -21,9% |
| Mese peggiore | -8,7% | -7,6% | -9,6% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo MTUM, QUAL, USMV, VLUE, SIZE (i simboli con ^ sono solo segnali); storia comune dal 2013-08-01. Esposizione lorda media 1,00, rotazione annua 5,36 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1223 | 937 | 536 |
| Media netta per seduta (pb) | 4,76 | 0,68 | 8,48 |
| Sharpe strategia | 0,82 | 0,10 | 0,77 |
| Sharpe confronto | 1,18 | 0,36 | 0,98 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
