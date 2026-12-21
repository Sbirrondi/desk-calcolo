# Azioni o Treasury secondo il credito high yield

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro) · Stato: in esame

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
