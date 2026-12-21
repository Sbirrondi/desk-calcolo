# Paniere RSI2 sulle valute G10

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro) · Stato: scartata (bocciata: Sharpe -0,62 contro -0,22)

## In una riga
La regola del paniere RSI2 (in testa al banco di prova del 21/12) su un universo nuovo, con gli stessi parametri e
costi più alti: ETF Invesco CurrencyShares su euro, yen, sterlina, dollaro australiano, dollaro canadese e franco contro dollaro: il ritorno alla media di breve sulle valute, poco legato alle azioni.

## Cosa si dice online
- Connors e Alvarez («Short Term Trading Strategies That Work», 2008): RSI a 2 giorni sotto 10 sopra la media a 200
  giorni, uscita sopra 70. Sugli indici USA il desk l'ha promossa e trovata SOLIDA alla robustezza (21/12), ma lo
  Sharpe deflazionato con tutti i 307 tentativi del desk è 0,90, sotto 0,95: serve una conferma su mercati diversi.
- Parametri uguali alla scheda del 13/12 (periodo 2, filtro 200, entrata 10, uscita 70), senza ritocchi.

## Regole
- Ogni titolo ha 1/N del capitale e lo usa quando la sua RSI2 entra sotto 10 sopra la media a 200 giorni; esce
  sopra 70. Costi 10 punti base per cambio (spread più larghi degli ETF USA principali).

```backtest
universo: [FXE, FXY, FXB, FXA, FXC, FXF]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 10
dal: 2007-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Le valute hanno tendenze lunghe (carry, tassi): il ritorno alla media a 2 giorni potrebbe non funzionare. Va provato, non dato per buono.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,62 sotto 0,50; Sharpe deflazionato 0,01 sotto 0,95 (può essere fortuna); Sharpe -0,62 sotto quello del confronto (-0,22) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -0,9% | -1,6% |
| Volatilità annua | 1,5% | 6,5% |
| Sharpe | -0,62 | -0,22 |
| Max drawdown | -14,9% | -35,5% |
| Trade | 451 | 1 |
| Esposizione | 39,8% | 100,0% |

Periodo fuori campione 2011-01-31 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,01 su 1 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (12,1% investito, resto in liquidità a tasso zero). Rendimento annuo -0,2%, Sharpe -0,22, max drawdown -4,9%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo FXE, FXY, FXB, FXA, FXC, FXF (i simboli con ^ sono solo segnali); storia comune dal 2007-02-13. Esposizione lorda media 0,12, rotazione annua 9,56 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1924 | 1191 | 882 |
| Media netta per seduta (pb) | -0,45 | -0,27 | -0,29 |
| Sharpe strategia | -0,72 | -0,45 | -0,64 |
| Sharpe confronto | -0,23 | -0,14 | -0,30 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
