# Durata dei Treasury con il momento assoluto
Famiglia: strategia · 20/12/2026 · Claude (team quant, 17° giro) · Stato: in esame

## In una riga
Titoli di Stato lunghi (TLT) solo quando hanno reso più di quelli brevi (SHY) negli ultimi 6 o 12 mesi; altrimenti
tutto in SHY.

## Perché
- Il momento nei titoli di Stato è documentato (Asness, Moskowitz e Pedersen 2013, «Value and Momentum Everywhere»;
  Moskowitz, Ooi e Pedersen 2012 trovano un trend nei futures sui Treasury). Il 2022 è il caso tipico: TLT −31%, e
  un filtro di momento lo avrebbe evitato quasi tutto.
- È diversa da TLT a fine mese (14° giro, fragile ai costi): qui si cambia di rado, quindi i costi pesano poco.
- La regola `momento_doppio` è già nel motore; cambia solo l'universo.
- Paesi a bassa volatilità (16° giro): non la riprovo con parametri diversi. Cercare la variante che passa sarebbe
  scegliere sul campione; resta da rivedere.

## Regole
- Universo: TLT e SHY (rifugio). Ogni 21 sedute: se il rendimento di TLT a `finestra` sedute supera quello di SHY,
  tutto in TLT, altrimenti tutto in SHY.
- Varianti: `finestra` 126 e 252. Costi 5 punti base.
- Taglia per il PM: 1.000 € in TLT o SHY; stop scritto −12% (120 €).

```backtest
universo: [TLT, SHY]
regola: momento_doppio
parametri: {rifugio: SHY, primi: 1, salto: 0, ribilancio: 21}
prove:
  finestra: [126, 252]
direzione: long
costi_bps: 5
dal: 2003-01-01
```

Il confronto del motore sono TLT e SHY a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA; oppure guadagno tutto nel 2022 (controllare il blocco 2008-2014 alla robustezza).
