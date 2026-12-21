# Bitcoin ed Ethereum solo sopra la media di lungo periodo
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: fuori gara dal 21/12 (doppione di «tendenza cripto cinque», correlazione 0,91 tra le curve: in campionato resta la migliore della famiglia). Prima: da rivedere (Sharpe 0,86 contro 0,74, drawdown -58% contro -76%, ma 27 trade su 30 e ultimo blocco 2025-26 negativo)

## In una riga
Tenere BTC ed ETH (pesi inversi alla volatilità) solo quando ciascuno è sopra la sua media a 50, 100 o 200 giorni.

## Cosa si dice online
- Liu e Tsyvinski («Risks and Returns of Cryptocurrency», RFS 2021) trovano un momento forte nelle cripto; i filtri
  di media mobile sono lo strumento più usato dai trader cripto. Il desk ha già una prova solo su ETH (29 trade, da
  rivedere): qui la versione a portafoglio, per avere più trade e meno dipendenza da un solo asset.
- Dati: Yahoo ha BTC dal 2014 ed ETH dal novembre 2017; la storia comune parte da lì (circa 9 anni). Il weekend si
  somma al lunedì.

## L'idea
Ogni asset lungo sopra la sua media, liquido sotto. Pesi 1/volatilità a 60 giorni. Ribilancio settimanale. Costi 20
pb (spread e commissioni cripto più alti).

```backtest
universo: [BTC-USD, ETH-USD]
regola: tendenza
parametri: {vol_finestra: 60, ribilancio: 5}
prove:
  media: [50, 100, 200]
direzione: long
costi_bps: 20
dal: 2017-11-10
```

## Cosa la smentirebbe
Sharpe fuori campione non migliore dei pesi uguali o drawdown peggiore.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · solo 27 trade fuori campione (minimo 30).

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 33,2% | 30,0% |
| Volatilità annua | 46,5% | 65,1% |
| Sharpe | 0,86 | 0,73 |
| Max drawdown | -57,6% | -76,3% |
| Trade | 27 | 1 |
| Esposizione | 61,0% | 100,0% |

Periodo fuori campione 2019-09-06 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 3 tentativi. Costi 20 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 9,4 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (54,8% investito, resto in liquidità a tasso zero). Rendimento annuo 21,9%, Sharpe 0,73, max drawdown -51,2%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo BTC-USD, ETH-USD (i simboli con ^ sono solo segnali); storia comune dal 2017-11-10. Esposizione lorda media 0,55, rotazione annua 5,30 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 915 | 590 | 397 |
| Media netta per seduta (pb) | 24,53 | 17,55 | -6,87 |
| Sharpe strategia | 1,16 | 1,18 | -0,42 |
| Sharpe confronto | 1,31 | 0,33 | 0,08 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
