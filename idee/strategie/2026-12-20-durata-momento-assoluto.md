# Durata dei Treasury con il momento assoluto
Famiglia: strategia · 20/12/2026 · Claude (team quant, 17° giro) · Stato: scartata (BOCCIATA: Sharpe 0,16 contro 0,34 di TLT+SHY a pesi uguali, Sharpe deflazionato 0,70; il momento sui Treasury entra tardi e rende meno del possesso)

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

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione 0,16 sotto 0,50; Sharpe deflazionato 0,70 sotto 0,95 (può essere fortuna); Sharpe 0,16 sotto quello del confronto (0,34) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,2% | 2,5% |
| Volatilità annua | 12,0% | 8,1% |
| Sharpe | 0,16 | 0,34 |
| Max drawdown | -26,6% | -28,5% |
| Trade | 39 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2007-10-17 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,70 su 2 tentativi. Costi 5 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 23,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 2,5%, Sharpe 0,34, max drawdown -28,5%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo TLT, SHY (i simboli con ^ sono solo segnali); storia comune dal 2003-01-02. Esposizione lorda media 1,00, rotazione annua 3,97 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2258 | 1292 | 1274 |
| Media netta per seduta (pb) | 1,22 | 0,81 | -0,07 |
| Sharpe strategia | 0,32 | 0,17 | -0,01 |
| Sharpe confronto | 0,42 | 0,25 | 0,33 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
