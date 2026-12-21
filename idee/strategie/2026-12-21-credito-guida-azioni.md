# Azioni o Treasury secondo il credito high yield

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro) · Stato: scartata (motore: da rivedere, Sharpe 0,54 contro 0,98 del 50/50 SPY-IEF, drawdown -42% contro -20%; il segnale cambia troppo spesso, rotazione 30 volte l'anno, e nel 2022 i Treasury non hanno protetto)

## In una riga
Quando le obbligazioni high yield fanno meglio dei Treasury a 7-10 anni (il credito è sereno) si tiene l'S&P 500,
altrimenti i Treasury.

## Cosa si dice online
- Il mercato del credito anticipa spesso quello azionario: gli spread si allargano prima dei ribassi delle azioni
  (Gilchrist e Zakrajšek 2012, «Credit spreads and business cycle fluctuations»; Philippon 2009). Chi ha i bond in
  portafoglio è più vicino al rischio di insolvenza e reagisce prima.
- Il rapporto di prezzo HYG/IEF è la versione negoziabile dello spread high yield (rende la differenza tra i due
  rendimenti totali). Lo usano molti tattici («risk-on/risk-off») come semaforo.
- Diverso dalle 5 promosse: non è ritorno alla media (RSI2), non è bassa volatilità né tendenza del prezzo
  dell'indice stesso; è un segnale di un altro mercato. Il regime macro promosso usa indici di tensione FRED con
  ritardo di pubblicazione: qui solo prezzi della sera prima.
- Rischio dichiarato: nel 2022 azioni e Treasury sono scesi insieme, il rifugio non ha protetto.

## Regole
- Segnali: HYG e IEF da Yahoo (rendimento totale), rapporto HYG/IEF. Sopra la sua media a `media` giorni → SPY;
  sotto → IEF. Peso dal giorno dopo.
- Varianti: `media` 50 e 100. Costi 5 punti base.
- Taglia per il PM: 1.000 € sempre investiti; stop scritto −10% dal massimo (100 €).

```backtest
universo: [SPY, IEF, "yahoo:HYG", "yahoo:IEF"]
regola: rapporto_regime
parametri: {ciclici: "SPY"}
prove:
  media: [50, 100]
direzione: long
costi_bps: 5
dal: 2007-04-11
```

Il confronto del motore è SPY e IEF a pesi uguali sempre investiti.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se il credito non batte il 50/50 fisso, il suo anticipo è già nei prezzi delle azioni.
- Correlazione con il regime macro promosso ≥ 0,7: sarebbe un doppione.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,54 sotto quello del confronto (0,98) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 5,7% | 8,2% |
| Volatilità annua | 11,6% | 8,5% |
| Sharpe | 0,54 | 0,98 |
| Max drawdown | -42,1% | -20,3% |
| Trade | 240 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-03-16 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,98 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 8,2%, Sharpe 0,98, max drawdown -20,3%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo SPY, IEF, yahoo:HYG, yahoo:IEF (i simboli con ^ sono solo segnali); storia comune dal 2007-04-11. Esposizione lorda media 1,00, rotazione annua 30,37 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1893 | 1191 | 882 |
| Media netta per seduta (pb) | 4,03 | 0,27 | 2,04 |
| Sharpe strategia | 0,98 | 0,05 | 0,41 |
| Sharpe confronto | 1,04 | 0,93 | 1,08 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
