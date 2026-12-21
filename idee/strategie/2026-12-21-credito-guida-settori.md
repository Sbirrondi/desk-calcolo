# Settori ciclici o difensivi secondo il credito high yield

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro) · Stato: in esame

## In una riga
Quando l'high yield fa meglio dei Treasury si tengono i settori ciclici USA, altrimenti quelli difensivi; resta
sempre in azioni.

## Cosa si dice online
- Stessa idea della scheda gemella (credito che anticipa le azioni, Gilchrist e Zakrajšek 2012), ma senza uscire
  dalle azioni: si sposta solo il peso tra settori sensibili al ciclo e settori difensivi.
- Il rapporto rame/oro con la stessa regola è stato scartato il 21/12 (0,56 contro 0,67): qui il segnale è il
  credito, che guarda direttamente al rischio d'impresa.

## Regole
- Segnali: HYG e IEF da Yahoo. Rapporto sopra la media a `media` giorni → finanziari, industriali, materiali e
  consumi discrezionali (XLF, XLI, XLB, XLY) a pesi uguali; sotto → utility, consumi di base e salute (XLU, XLP, XLV).
- Varianti: `media` 50 e 100. Costi 5 punti base.
- Taglia per il PM: 1.000 € sempre investiti; stop scritto −10% dal massimo (100 €).

```backtest
universo: [XLF, XLI, XLB, XLY, XLU, XLP, XLV, "yahoo:HYG", "yahoo:IEF"]
regola: rapporto_regime
parametri: {ciclici: "XLF,XLI,XLB,XLY"}
prove:
  media: [50, 100]
direzione: long
costi_bps: 5
dal: 2007-04-11
```

Il confronto del motore sono i sette settori a pesi uguali sempre investiti.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o vantaggio che si spegne nei terzi del periodo come per rame/oro.
