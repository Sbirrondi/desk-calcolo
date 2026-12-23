# Regime d'inflazione: materie prime e oro quando l'inflazione attesa sale, Treasury quando scende
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: in prova

## In una riga
Il rapporto tra Treasury protetti dall'inflazione (TIP) e Treasury normali (IEF) misura l'inflazione attesa dal mercato.
Sopra la sua media si tengono materie prime e oro, sotto si tengono Treasury. Si cerca la gamba che difende il nucleo
negli anni come il 2022, quando azioni e obbligazioni scendono insieme.

## Perché
- Neville, Draaisma, Funnell, Harvey e Van Hemert 2021, «The Best Strategies for Inflationary Times»: nei periodi
  d'inflazione in salita materie prime e trend hanno difeso, azioni e obbligazioni no.
- Famiglia mai provata dal desk: il rapporto rame/oro e HYG/IEF guardano la crescita e il credito, non l'inflazione.
- Limite noto: il rapporto TIP/IEF risente anche della durata diversa dei due fondi; la regola resta semplice di proposito.

## Regole, scritte prima della prova (23/12/2026)
- Segnale: TIP/IEF sopra la sua media a `media` sedute → DBC e GLD a pesi uguali; sotto → IEF. Il peso vale da domani.
- Varianti dichiarate (2): media 100 o 200.
- Costi 40 punti base per unità scambiata (commissione minima di un ordine su una quota di poche centinaia di euro).
- Strumento UE: materie prime diversificate UCITS (es. iShares Diversified Commodity Swap), oro fisico ETC su Xetra,
  IBTM/IUSM per i Treasury 7-10 anni.
- Promossa solo con la regola del motore **e** la regola del nucleo (config/contributo_nucleo.yaml), come sopra.

```backtest
universo: [DBC, GLD, IEF, "yahoo:TIP", "yahoo:IEF"]
regola: rapporto_regime
parametri: {ciclici: "DBC,GLD"}
prove:
  media: [100, 200]
direzione: long
costi_bps: 40
dal: 2006-03-01
```

Il confronto del motore sono DBC, GLD e IEF a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o nessun contributo al nucleo dopo le tasse (in particolare se non toglie drawdown).
