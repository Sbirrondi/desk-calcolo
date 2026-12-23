# Regime d'inflazione: materie prime e oro quando l'inflazione attesa sale, Treasury quando scende
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: BOCCIATA (23/12: fuori campione dal 4/2010 Sharpe −0,34 contro 0,49, −4,2% l'anno, drawdown −62%; contro SPY tenuto 13,5% l'anno. Usa anche Treasury, che il conto vero non tiene. Famiglia chiusa)

## In una riga
Il rapporto tra Treasury protetti dall'inflazione (TIP) e Treasury normali (IEF) misura l'inflazione attesa dal mercato.
Sopra la sua media si tengono materie prime e oro, sotto si tengono Treasury. Si cerca la gamba che difende il nucleo
negli anni come il 2022, quando azioni e obbligazioni scendono insieme.

## Perché
- Neville, Draaisma, Funnell, Harvey e Van Hemert 2021, «The Best Strategies for Inflationary Times»: nei periodi
  d'inflazione in salita materie prime e trend hanno difeso, azioni e obbligazioni no.
- Famiglia mai provata dal desk: il rapporto rame/oro e HYG/IEF guardano la crescita e il credito, non l'inflazione.
- Limite noto: il rapporto TIP/IEF risente anche della durata diversa dei due fondi; la regola resta semplice di proposito.

## Regole, scritte prima della prova (23/12/2026)
- Segnale: TIP/IEF sopra la sua media a `media` sedute → DBC e GLD a pesi uguali; sotto → IEF. Il peso vale da domani.
- Varianti dichiarate (2): media 100 o 200.
- Costi 40 punti base per unità scambiata (commissione minima di un ordine su una quota di poche centinaia di euro).
- Strumento UE: materie prime diversificate UCITS (es. iShares Diversified Commodity Swap), oro fisico ETC su Xetra,
  IBTM/IUSM per i Treasury 7-10 anni.
- Promossa solo con la regola del motore **e** la regola del nucleo (config/contributo_nucleo.yaml), come sopra.

```backtest
universo: [DBC, GLD, IEF, "yahoo:TIP", "yahoo:IEF"]
regola: rapporto_regime
parametri: {ciclici: "DBC,GLD"}
prove:
  media: [100, 200]
direzione: long
costi_bps: 40
dal: 2006-03-01
```

Il confronto del motore sono DBC, GLD e IEF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o nessun contributo al nucleo dopo le tasse (in particolare se non toglie drawdown).

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,34 sotto 0,50; Sharpe deflazionato 0,07 sotto 0,95 (può essere fortuna); Sharpe -0,34 sotto quello del confronto (0,49) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -4,2% | 4,3% |
| Volatilità annua | 11,0% | 9,5% |
| Sharpe | -0,34 | 0,49 |
| Max drawdown | -62,0% | -35,1% |
| Trade | 276 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2010-04-28 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,07 su 2 tentativi. Costi 40 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 20,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 4,3%, Sharpe 0,49, max drawdown -35,1%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 4,0%, Sharpe 0,52, max drawdown -29,0%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,49 contro -0,34); pesi medi fissi della strategia (Sharpe 0,52 contro -0,34).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse -2,9 punti contro il nucleo, drawdown -15,9% contro -19,5% (nucleo) e -14,9% (nucleo con più Treasury).

| 2010-04-30 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,8% | 8,4% | 6,9% |
| Drawdown (settimanale) | -19,5% | -14,9% | -15,9% |
| Mese peggiore | -8,7% | -7,6% | -8,4% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: vincola la promozione. Strategia in dollari, convertiti in euro.

Universo DBC, GLD, IEF, yahoo:TIP, yahoo:IEF (i simboli con ^ sono solo segnali); storia comune dal 2006-03-01. Esposizione lorda media 1,00, rotazione annua 22,59 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2073 | 1234 | 883 |
| Media netta per seduta (pb) | -0,67 | -0,95 | -4,11 |
| Sharpe strategia | -0,16 | -0,23 | -0,87 |
| Sharpe confronto | 0,54 | 1,02 | -0,17 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
