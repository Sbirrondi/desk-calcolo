# Paesi sviluppati a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 16° giro) · Stato: in esame

## In una riga
I 3 mercati azionari nazionali (ETF iShares MSCI) meno volatili degli ultimi 3 o 6 mesi, a pesi uguali, ogni mese.

## Perché
- Seconda prova fuori campione della regola dei settori USA, su un universo diverso: paesi invece di settori.
  La rotazione per momento sugli stessi paesi europei (13/12) è rimasta da rivedere; qui la scelta è per rischio.
- Rischio dichiarato: tra paesi la bassa volatilità sceglie spesso Svizzera e Giappone (valute rifugio), quindi è
  anche una scommessa sulle valute. Il motore misura in dollari.

## Regole
- Universo: EWG, EWU, EWQ, EWI, EWP, EWN, EWL, EWD, EWJ, EWA, EWC, EWH. Ogni 21 sedute: i 3 con la volatilità più
  bassa sulle ultime `finestra` sedute.
- Varianti: `finestra` 63 e 126. Costi 10 punti base.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [EWG, EWU, EWQ, EWI, EWP, EWN, EWL, EWD, EWJ, EWA, EWC, EWH]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 10
dal: 1997-01-01
```

Il confronto del motore sono i 12 paesi a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, oppure promossa solo nel blocco 2008-2012 (crisi del debito europeo).
