# Coppia Volkswagen e BMW

Famiglia: strategia · 20/12/2026 · Claude (team quant, 22° giro) · Stato: scartata (BOCCIATA: Sharpe -0,14 contro 0,43 dei due titoli)

## In una riga
Pairs trading tra Volkswagen e BMW: si compra la più debole e si vende la più forte quando lo scarto tra le due si allarga
troppo, e si chiude quando rientra.

## Cosa si dice online
- Gatev, Goetzmann e Rouwenhorst (2006, «Pairs Trading», Review of Financial Studies): coppie di titoli simili
  rendono in eccesso tornando verso la media, ma il vantaggio si è ridotto dopo il 2000 e dipende dai costi.
- Perché questa coppia: due costruttori tedeschi con gli stessi fattori (Cina, dazi, elettrico, euro).
- Il desk ha scartato coppie USA e di paesi (KO/PEP, EWA/EWC il 13/12); le coppie europee non erano mai state
  provate. Si usano gli stessi parametri del 13/12, senza ritocchi, e quattro coppie insieme: con più tentativi una
  promozione isolata va presa con cautela.

## Regole
- Universo: VOW3.DE e BMW.DE. Spread = log A − beta·log B con beta su `finestra` giorni; entra oltre ±`entrata` deviazioni,
  esce sotto ±0,5, si ferma oltre ±4 (relazione rotta). Pesi lordi 1.
- Varianti: `finestra` 60 e 120, `entrata` 1,5 e 2. Costi 10 punti base (titoli europei e lato corto).
- Taglia per il PM: 1.000 € lordi per coppia (500 per lato); stop scritto −5% sulla coppia (50 €).

```backtest
universo: [VOW3.DE, BMW.DE]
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

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,14 sotto 0,50; Sharpe deflazionato 0,17 sotto 0,95 (può essere fortuna); Sharpe -0,14 sotto quello del confronto (0,43) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -2,5% | 8,6% |
| Volatilità annua | 12,2% | 30,1% |
| Sharpe | -0,14 | 0,43 |
| Max drawdown | -64,9% | -66,7% |
| Trade | 239 | 1 |
| Esposizione | 46,7% | 100,0% |

Periodo fuori campione 2005-04-14 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,17 su 4 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 27,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (46,7% investito, resto in liquidità a tasso zero). Rendimento annuo 5,1%, Sharpe 0,43, max drawdown -38,5%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo VOW3.DE, BMW.DE (i simboli con ^ sono solo segnali); storia comune dal 2000-01-03. Esposizione lorda media 0,47, rotazione annua 12,80 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2617 | 1514 | 1383 |
| Media netta per seduta (pb) | 0,63 | 0,49 | -4,46 |
| Sharpe strategia | 0,17 | 0,14 | -0,61 |
| Sharpe confronto | 0,36 | 0,86 | 0,22 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
