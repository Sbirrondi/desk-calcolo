# Settori ciclici o difensivi secondo il rapporto rame/oro

Famiglia: strategia · 21/12/2026 · Claude (team quant, 23° giro) · Stato: scartata (il motore dice DA RIVEDERE, ma rende meno dei sei settori sempre tenuti: Sharpe 0,56 contro 0,67, 8,2% contro 10,2% l'anno, drawdown appena migliore -44,7% contro -47,9%; il vantaggio si spegne nel tempo, Sharpe per terzi 0,94 → 0,60 → 0,20, quindi niente campionato)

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

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,56 sotto quello del confronto (0,67) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 8,2% | 10,2% |
| Volatilità annua | 16,4% | 16,6% |
| Sharpe | 0,56 | 0,67 |
| Max drawdown | -44,7% | -47,9% |
| Trade | 876 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2005-12-05 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 26,3 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 10,2%, Sharpe 0,67, max drawdown -47,9%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLI, XLB, XLY, XLU, XLP, XLV, yahoo:HG=F, yahoo:GC=F (i simboli con ^ sono solo segnali); storia comune dal 2000-08-30. Esposizione lorda media 1,00, rotazione annua 28,56 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2517 | 1409 | 1374 |
| Media netta per seduta (pb) | 4,67 | 3,64 | 1,84 |
| Sharpe strategia | 0,94 | 0,60 | 0,20 |
| Sharpe confronto | 0,90 | 0,88 | 0,47 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
