# Paniere RSI2 su Asia-Pacifico ed emergenti

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro) · Stato: scartata (motore: da rivedere, Sharpe 0,36 contro 0,41, drawdown peggiore; il ritorno alla media a 2 giorni non regge su Asia ed emergenti)

## In una riga
La regola del paniere RSI2 (in testa al banco di prova del 21/12) su un universo nuovo, con gli stessi parametri e
costi più alti: ETF USA su Giappone, Australia, Hong Kong, Singapore, Taiwan, Corea, Brasile e Messico: seconda verifica fuori dagli USA e dall'Europa, su mercati con orari e cicli diversi.

## Cosa si dice online
- Connors e Alvarez («Short Term Trading Strategies That Work», 2008): RSI a 2 giorni sotto 10 sopra la media a 200
  giorni, uscita sopra 70. Sugli indici USA il desk l'ha promossa e trovata SOLIDA alla robustezza (21/12), ma lo
  Sharpe deflazionato con tutti i 307 tentativi del desk è 0,90, sotto 0,95: serve una conferma su mercati diversi.
- Parametri uguali alla scheda del 13/12 (periodo 2, filtro 200, entrata 10, uscita 70), senza ritocchi.

## Regole
- Ogni titolo ha 1/N del capitale e lo usa quando la sua RSI2 entra sotto 10 sopra la media a 200 giorni; esce
  sopra 70. Costi 10 punti base per cambio (spread più larghi degli ETF USA principali).

```backtest
universo: [EWJ, EWA, EWH, EWS, EWT, EWY, EWZ, EWW]
regola: paniere_rsi
parametri: {periodo: 2, filtro: 200, entrata: 10, uscita: 70}
direzione: long
costi_bps: 10
dal: 2001-01-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA. Se regge anche qui, insieme al paniere europeo, il ritorno alla media a 2 giorni è un fenomeno generale delle azioni.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe fuori campione 0,36 sotto 0,50.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,0% | 7,1% |
| Volatilità annua | 5,9% | 23,4% |
| Sharpe | 0,36 | 0,41 |
| Max drawdown | -11,2% | -62,0% |
| Trade | 1032 | 1 |
| Esposizione | 43,4% | 100,0% |

Periodo fuori campione 2006-03-16 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,95 su 1 tentativi. Costi 10 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 25,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (13,3% investito, resto in liquidità a tasso zero). Rendimento annuo 1,2%, Sharpe 0,41, max drawdown -10,7%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo EWJ, EWA, EWH, EWS, EWT, EWY, EWZ, EWW (i simboli con ^ sono solo segnali); storia comune dal 2001-01-02. Esposizione lorda media 0,13, rotazione annua 12,71 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2457 | 1393 | 1375 |
| Media netta per seduta (pb) | 0,69 | 0,96 | 1,01 |
| Sharpe strategia | 0,26 | 0,44 | 0,53 |
| Sharpe confronto | 0,39 | 0,73 | 0,33 |
| Esito sullo Sharpe | debole | debole | favorevole |

**Sharpe favorevole solo in stress.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
