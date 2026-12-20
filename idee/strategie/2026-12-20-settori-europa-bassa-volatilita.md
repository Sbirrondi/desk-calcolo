# Settori europei a bassa volatilità
Famiglia: strategia · 20/12/2026 · Claude (team quant, 16° giro) · Stato: in esame

## In una riga
La stessa regola dei settori USA a bassa volatilità (promossa e solida il 20/12), provata sui 12 settori STOXX Europe
600 quotati a Xetra: i 3 meno volatili, pesi uguali, ogni mese.

## Perché
- È la prova fuori campione più onesta della promossa del 15° giro: stessa regola, stessi parametri candidati, un altro
  mercato. Se l'anomalia è vera (Baker, Bradley e Wurgler 2011; Blitz e van Vliet 2007 la trovano anche in Europa)
  deve reggere qui; se è un caso dei settori USA, qui cade.
- Per il PM conta di più: sono ETF in euro, comprabili senza rischio di cambio.

## Regole
- Universo: EXV1, EXV3, EXV4, EXV6, EXH1, EXH3, EXH4, EXH9, EXV2, EXV5, EXH5, EXH7 (Xetra, iShares STOXX Europe 600
  settoriali). Ogni 21 sedute: i 3 con la deviazione standard dei rendimenti più bassa sulle ultime `finestra` sedute.
- Varianti: `finestra` 63 e 126 (le stesse dei settori USA). Costi 15 punti base, come per gli altri ETF europei.
- Taglia per il PM: 1.000 € in tre ETF; stop scritto −15% sul paniere (150 €).

```backtest
universo: [EXV1.DE, EXV3.DE, EXV4.DE, EXV6.DE, EXH1.DE, EXH3.DE, EXH4.DE, EXH9.DE, EXV2.DE, EXV5.DE, EXH5.DE, EXH7.DE]
regola: bassa_volatilita
parametri: {primi: 3, ribilancio: 21}
prove:
  finestra: [63, 126]
direzione: long
costi_bps: 15
```

Il confronto del motore sono i 12 settori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: allora la promossa USA va tenuta con più cautela (possibile caso di un solo mercato).
