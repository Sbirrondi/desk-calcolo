# Momento relativo sulle materie prime
Famiglia: strategia · 20/12/2026 · Claude (team quant, 18° giro) · Stato: scartata (BOCCIATA: Sharpe -0,08 contro 0,20 dei pesi uguali, drawdown -77% contro -52%; dal 2014 il momento sugli ETF di materie prime finisce su gas e petrolio nei crolli)

## In una riga
Ogni mese le 3 materie prime (ETF su petrolio, gas, benzina, oro, argento, metalli di base, agricoli) con il rendimento
migliore da 12 o 6 mesi fa a 1 mese fa, a pesi uguali.

## Perché
- Il momento tra materie prime è uno dei più documentati (Miffre e Rallis 2007, «Momentum strategies in commodity
  futures markets»; Erb e Harvey 2006): le materie in tendenza restano in tendenza per scorte e cicli di offerta lenti.
- Il desk non ha ancora una strategia tra materie prime diverse: i metalli in tendenza (13/12) e la rottura dell'oro
  sono state scartate, ma erano tendenza assoluta su pochi metalli.
- Uso ETF e non i futures continui di Yahoo: le serie `=F` saltano a ogni rinnovo del contratto e falserebbero il
  momento. Gli ETF incorporano il costo del rinnovo, che è un costo vero.
- Rischio dichiarato: storia corta (gli ETF agricoli partono nel 2010) e costi più alti (15 punti base).

## Regole
- Universo: USO, UNG, UGA, GLD, SLV, DBB, DBA, CORN, WEAT, SOYB. Ogni 21 sedute: rendimento da `finestra` a 21
  sedute fa; i 3 migliori a 1/3 ciascuno.
- Varianti: `finestra` 126 e 252. Costi 15 punti base.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −20% sul paniere (200 €).

```backtest
universo: [USO, UNG, UGA, GLD, SLV, DBB, DBA, CORN, WEAT, SOYB]
regola: momento_relativo
parametri: {salto: 21, primi: 3, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
dal: 2010-01-01
```

Il confronto del motore sono i 10 ETF a pesi uguali (un confronto debole: le materie prime hanno reso poco dal 2011).

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure Sharpe sotto 0,5 anche se batte il confronto (battere un paniere che perde non
  basta).

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,08 sotto 0,50; Sharpe deflazionato 0,38 sotto 0,95 (può essere fortuna); Sharpe -0,08 sotto quello del confronto (0,20) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -4,1% | 1,8% |
| Volatilità annua | 22,4% | 14,8% |
| Sharpe | -0,08 | 0,20 |
| Max drawdown | -76,9% | -51,5% |
| Trade | 108 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2014-10-07 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,38 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 15,2 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 1,8%, Sharpe 0,20, max drawdown -51,5%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo USO, UNG, UGA, GLD, SLV, DBB, DBA, CORN, WEAT, SOYB (i simboli con ^ sono solo segnali); storia comune dal 2011-09-19. Esposizione lorda media 1,00, rotazione annua 8,09 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1233 | 1076 | 760 |
| Media netta per seduta (pb) | 3,41 | 0,56 | -9,02 |
| Sharpe strategia | 0,42 | 0,07 | -0,80 |
| Sharpe confronto | 0,61 | 0,37 | -0,45 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
