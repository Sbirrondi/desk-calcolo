# Carry della curva euro: Bund lunghi solo a curva inclinata
Famiglia: strategia · 22/12/2026 · Claude (team quant, regola del nucleo) · Stato: in esame

## In una riga
Titoli di Stato dell'area euro: si tengono le scadenze 7-10 anni e 15-30 anni quando il Bund decennale rende più del
tasso a 3 mesi tedesco di almeno una soglia; altrimenti tutto sulla scadenza 1-3 anni.

## Perché
- Carry: Koijen, Moskowitz, Pedersen e Vrugt 2018, «Carry»; Fama e Bliss 1987: a curva inclinata allungare la scadenza
  paga un premio, a curva piatta o invertita no.
- Diversa da quelle già provate: la scelta della scadenza sui Treasury (momento e curva) è chiusa dopo due prove; qui
  non c'è il momento, e la curva è quella tedesca. La versione euro col momento è la migliore della famiglia (0,41).
- In euro: per chi investe in euro una gamba in euro che rende toglie anche rischio di cambio. La domanda è
  sempre: **aggiunge al nucleo 70/30 dopo le tasse?** (`config/contributo_nucleo.yaml`).

## Regole, scritte prima della prova
- Ogni 21 sedute. Pendenza = rendimento del Bund a 10 anni (FRED IRLTLT01DEM156N, mensile) meno tasso a 3 mesi
  (FRED IR3TIB01DEM156N), con il ritardo di pubblicazione della sorgente `fred:`. Sopra la soglia: metà IBGM, metà
  IBGL; sotto: tutto IBGS. Due varianti di soglia (0 e 1 punto); la walk-forward sceglie. Costi 10 punti base.
- Strumenti acquistabili da un conto UE: iShares Euro Government Bond 1-3yr (IBGS, IE00B14X4Q57), 7-10yr (IBGM,
  IE00B1FZS806), 15-30yr (IBGL, IE00B1FZS913), su Amsterdam e Xetra in euro. Tasse al 12,5% sulla parte in titoli
  di Stato (da confermare con il commercialista).

```backtest
universo: [IBGM.AS, IBGL.AS, IBGS.AS, "fred:IRLTLT01DEM156N", "fred:IR3TIB01DEM156N"]
regola: pendenza_curva
parametri: {lungo: "fred:IRLTLT01DEM156N", breve: "fred:IR3TIB01DEM156N", rifugio: IBGS.AS, ribilancio: 21}
prove:
  soglia: [0.0, 1.0]
direzione: long
costi_bps: 10
dal: 2007-01-01
```

## Cosa la smentirebbe
- Contributo al nucleo «non aggiunge» (stessa regola della scheda sulla tendenza). Nessun ritocco dopo la prima corsa.
