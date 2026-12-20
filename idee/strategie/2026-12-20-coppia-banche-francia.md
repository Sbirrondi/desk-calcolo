# Coppia BNP Paribas e Société Générale

Famiglia: strategia · 20/12/2026 · Claude (team quant, 22° giro) · Stato: in esame

## In una riga
Pairs trading tra BNP Paribas e Société Générale: si compra la più debole e si vende la più forte quando lo scarto tra le due si allarga
troppo, e si chiude quando rientra.

## Cosa si dice online
- Gatev, Goetzmann e Rouwenhorst (2006, «Pairs Trading», Review of Financial Studies): coppie di titoli simili
  rendono in eccesso tornando verso la media, ma il vantaggio si è ridotto dopo il 2000 e dipende dai costi.
- Perché questa coppia: due grandi banche francesi con lo stesso mercato, la stessa vigilanza BCE e gli stessi tassi.
- Il desk ha scartato coppie USA e di paesi (KO/PEP, EWA/EWC il 13/12); le coppie europee non erano mai state
  provate. Si usano gli stessi parametri del 13/12, senza ritocchi, e quattro coppie insieme: con più tentativi una
  promozione isolata va presa con cautela.

## Regole
- Universo: BNP.PA e GLE.PA. Spread = log A − beta·log B con beta su `finestra` giorni; entra oltre ±`entrata` deviazioni,
  esce sotto ±0,5, si ferma oltre ±4 (relazione rotta). Pesi lordi 1.
- Varianti: `finestra` 60 e 120, `entrata` 1,5 e 2. Costi 10 punti base (titoli europei e lato corto).
- Taglia per il PM: 1.000 € lordi per coppia (500 per lato); stop scritto −5% sulla coppia (50 €).

```backtest
universo: [BNP.PA, GLE.PA]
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
