# Settori ciclici o difensivi secondo il rapporto rame/oro

Famiglia: strategia · 21/12/2026 · Claude (team quant, 23° giro) · Stato: in esame

## In una riga
Quando il rame sale più dell'oro (il mercato si aspetta crescita) si tengono i settori ciclici USA, altrimenti
quelli difensivi.

## Cosa si dice online
- Il rapporto rame/oro è un indicatore classico dei macro (Gundlach lo usa per il decennale): il rame segue la domanda
  industriale, l'oro la paura. Sale con le attese di crescita e con i rendimenti, scende in recessione.
- Diverso dal regime macro del desk (promosso il 13/12), che usa indici di tensione FRED con ritardi di
  pubblicazione: qui ci sono solo prezzi di mercato della sera prima.
- Rischio dichiarato: il rapporto risente anche di offerta di rame (Cile, Cina) e acquisti d'oro delle banche
  centrali (2022-26), che non c'entrano con il ciclo.

## Regole
- Segnali: rame (HG=F) e oro (GC=F) da Yahoo, solo per il segnale. Rapporto sopra la sua media a `media` giorni →
  industriali, materiali e consumi discrezionali (XLI, XLB, XLY) a pesi uguali; sotto → utility, consumi di base e
  salute (XLU, XLP, XLV).
- Varianti: `media` 100 e 200. Costi 5 punti base.
- Taglia per il PM: 1.000 € sempre investiti; stop scritto −10% dal massimo (100 €).

```backtest
universo: [XLI, XLB, XLY, XLU, XLP, XLV, "yahoo:HG=F", "yahoo:GC=F"]
regola: rapporto_regime
parametri: {ciclici: "XLI,XLB,XLY"}
prove:
  media: [100, 200]
direzione: long
costi_bps: 5
dal: 2000-01-01
```

Il confronto del motore sono i sei settori a pesi uguali sempre investiti.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se scegliere tra ciclici e difensivi con il rapporto non batte il tenerli tutti, il
  segnale è già nei prezzi dei settori.
