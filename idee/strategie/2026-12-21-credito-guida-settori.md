# Settori ciclici o difensivi secondo il credito high yield

Famiglia: strategia · 21/12/2026 · Claude (team quant, 25° giro) · Stato: scartata (motore: da rivedere, Sharpe 0,66 contro 0,80 dei sette settori, drawdown -39% contro -35%, debole in tutti i regimi; famiglia «credito come regime» chiusa, non rifare varianti)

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

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe 0,66 sotto quello del confronto (0,80) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 9,7% | 11,9% |
| Volatilità annua | 16,0% | 15,7% |
| Sharpe | 0,66 | 0,80 |
| Max drawdown | -39,1% | -34,7% |
| Trade | 840 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2011-03-16 → 2026-12-21 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 19,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 11,9%, Sharpe 0,80, max drawdown -34,7%. Il drawdown della strategia è peggiore. Il confronto è diagnostico e non cambia il verdetto.

Universo XLF, XLI, XLB, XLY, XLU, XLP, XLV, yahoo:HYG, yahoo:IEF (i simboli con ^ sono solo segnali); storia comune dal 2007-04-11. Esposizione lorda media 1,00, rotazione annua 31,24 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1893 | 1191 | 882 |
| Media netta per seduta (pb) | 3,15 | 3,60 | 7,13 |
| Sharpe strategia | 0,64 | 0,59 | 0,80 |
| Sharpe confronto | 0,79 | 0,78 | 0,94 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
