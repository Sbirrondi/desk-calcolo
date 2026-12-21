# Coppia Enel e Iberdrola

Famiglia: strategia · 20/12/2026 · Claude (team quant, 22° giro) · Stato: scartata (BOCCIATA: Sharpe -0,13 contro 0,56)

## In una riga
Pairs trading tra Enel e Iberdrola: si compra la più debole e si vende la più forte quando lo scarto tra le due si allarga
troppo, e si chiude quando rientra.

## Cosa si dice online
- Gatev, Goetzmann e Rouwenhorst (2006, «Pairs Trading», Review of Financial Studies): coppie di titoli simili
  rendono in eccesso tornando verso la media, ma il vantaggio si è ridotto dopo il 2000 e dipende dai costi.
- Perché questa coppia: le due grandi utility integrate del Sud Europa, con reti regolate e rinnovabili.
- Il desk ha scartato coppie USA e di paesi (KO/PEP, EWA/EWC il 13/12); le coppie europee non erano mai state
  provate. Si usano gli stessi parametri del 13/12, senza ritocchi, e quattro coppie insieme: con più tentativi una
  promozione isolata va presa con cautela.

## Regole
- Universo: ENEL.MI e IBE.MC. Spread = log A − beta·log B con beta su `finestra` giorni; entra oltre ±`entrata` deviazioni,
  esce sotto ±0,5, si ferma oltre ±4 (relazione rotta). Pesi lordi 1.
- Varianti: `finestra` 60 e 120, `entrata` 1,5 e 2. Costi 10 punti base (titoli europei e lato corto).
- Taglia per il PM: 1.000 € lordi per coppia (500 per lato); stop scritto −5% sulla coppia (50 €).

```backtest
universo: [ENEL.MI, IBE.MC]
regola: coppia
parametri: {uscita: 0.5, arresto: 4}
prove:
  finestra: [60, 120]
  entrata: [1.5, 2.0]
direzione: long_short
costi_bps: 10
dal: 2000-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, oppure promossa ma fragile alla robustezza (costi doppi o finestre vicine).

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,13 sotto 0,50; Sharpe deflazionato 0,06 sotto 0,95 (può essere fortuna); Sharpe -0,13 sotto quello del confronto (0,56) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -1,8% | 10,7% |
| Volatilità annua | 9,9% | 23,0% |
| Sharpe | -0,13 | 0,56 |
| Max drawdown | -45,3% | -63,3% |
| Trade | 306 | 1 |
| Esposizione | 50,1% | 100,0% |

Periodo fuori campione 2005-04-25 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,06 su 4 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (50,1% investito, resto in liquidità a tasso zero). Rendimento annuo 5,9%, Sharpe 0,56, max drawdown -35,5%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo ENEL.MI, IBE.MC (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,50, rotazione annua 15,56 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2634 | 1515 | 1391 |
| Media netta per seduta (pb) | -0,73 | 0,53 | -1,25 |
| Sharpe strategia | -0,27 | 0,13 | -0,23 |
| Sharpe confronto | 0,62 | 0,89 | 0,29 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
