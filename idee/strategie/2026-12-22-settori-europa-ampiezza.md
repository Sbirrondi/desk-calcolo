# Settori europei per momento, investiti solo se il mercato è largo
Famiglia: strategia · 22/12/2026 · Claude (cantiere di giorno, B-178) · Stato: in esame

## In una riga
La rotazione dei settori europei già promossa, ma in liquidità quando meno di metà delle grandi azioni dell'Eurozona sta
sopra la propria media a 200 giorni.

## Cosa si dice online
Il filtro dell'ampiezza è diffuso tra chi segue le tendenze. Una ricerca pubblica recente
([Breadth-thrust ETF research](https://phuazz.github.io/breadth-thrust-etf/), dati simulati) lo misura: con le soglie
scelte sul campione aggiunge circa 0,05 di Sharpe e toglie 6,6 punti di drawdown, ma nelle finestre fuori campione
2024-2026 costa circa 0,13 di Sharpe. Gli autori lo chiamano un'assicurazione, non un vantaggio.

## L'idea
Stessi 12 ETF, stesse finestre e stessi costi di `2026-12-13-settori-europa-momento.md`. A ogni ribilancio mensile, se la
quota dei titoli sopra la media a 200 sedute è sopra il 50% si comprano i 3 settori migliori, altrimenti si resta in
liquidità (a tasso zero) fino al ribilancio dopo. La soglia del 50% viene dal compito ed è scritta prima della corsa: non si
provano altre soglie né altri panieri.

**Bias dichiarato:** il paniere sono 40 grandi azioni di oggi (le stesse di `2026-12-14-momento-azioni-eurozona.md`).
Quelle uscite dall'indice mancano, quindi l'ampiezza del passato risulta un po' più alta del vero e il filtro scatta un po'
meno spesso.

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE, "ampiezza:EUROZONA"]
regola: momento_ampiezza
parametri: {salto: 21, primi: 3, ribilancio: 21, soglia: 50}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Il confronto che conta è con la rotazione senza filtro (Sharpe 0,68, drawdown −33,2% nella corsa del 22/12). Il filtro
serve solo se lo Sharpe resta almeno pari e il drawdown migliora; se il drawdown migliora soltanto perché si è meno
investiti, non serve.
