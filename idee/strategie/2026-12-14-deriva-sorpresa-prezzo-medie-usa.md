# Deriva dopo i conti misurata col prezzo (mossa reale contro tipica), aziende medie USA
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: fuori gara dal 21/12 (doppione di «deriva utili medie usa», correlazione 0,82 tra le curve: in campionato resta la migliore della famiglia). Prima: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore senza margine: Sharpe 0,81 contro 0,89 dei pesi uguali e 0,92 della versione con la SUE)

## In una riga
Dopo i conti, compra le aziende medie USA che si sono mosse molto più del solito al rialzo, e tienile finché la
sorpresa è fresca (63 sedute).

## Cosa si dice online
Brandt, Kishore, Santa-Clara e Venkatachalam (2008): la reazione anomala del prezzo ai conti (EAR) predice la deriva
meglio della sorpresa contabile (SUE), e le due sono in parte indipendenti. Chan, Jegadeesh e Lakonishok (1996)
trovano lo stesso. Qui la «mossa attesa» dalle opzioni non ha uno storico gratis (lo storico del desk parte ora, due
voci): la sostituisco con la deviazione delle ultime 8 reazioni dello stesso titolo, che è la mossa tipica. Il valore
è reazione ÷ mossa tipica (2 vuol dire il doppio del solito).
- Date dei conti da Yahoo; il momento (prima o dopo l'apertura) dall'orario, altrimenti reazione su due sedute.
- Bias di sopravvivenza come nella versione SUE: conta la differenza dai pesi uguali, non il livello.

## L'idea
Stesse 46 aziende medie della SUE (Sharpe 0,92 contro 0,89), così il confronto tra le due misure è diretto. Ogni
settimana lunghi sulle 5 o 8 con il valore più alto, almeno 1 (oltre la mossa tipica). Costi 15 pb.

```backtest
universo: [WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, "ear:WSM", "ear:RS", "ear:CSL", "ear:LII", "ear:TTC", "ear:SNA", "ear:MKSI", "ear:OC", "ear:DCI", "ear:GGG", "ear:NDSN", "ear:JKHY", "ear:MANH", "ear:POOL", "ear:WST", "ear:TXRH", "ear:DPZ", "ear:CHE", "ear:EXPO", "ear:ROL", "ear:FDS", "ear:MSA", "ear:AOS", "ear:ATR", "ear:BMI", "ear:CBSH", "ear:CW", "ear:EME", "ear:EXP", "ear:FIX", "ear:GATX", "ear:ITT", "ear:KNX", "ear:LECO", "ear:LSTR", "ear:MUSA", "ear:NEU", "ear:ORI", "ear:RLI", "ear:SCI", "ear:SEIC", "ear:THO", "ear:UFPI", "ear:WSO", "ear:WTS", "ear:WWD"]
regola: deriva_utili
parametri: {ribilancio: 5, soglia: 1.0, fonte: ear}
prove:
  primi: [5, 8]
direzione: long
costi_bps: 15
dal: 2010-06-01
```

## Cosa la smentirebbe
Sharpe non vicino ai pesi uguali delle stesse 46, o non migliore della versione SUE.

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 17,3% | 16,3% |
| Volatilità annua | 21,0% | 19,3% |
| Sharpe | 0,87 | 0,88 |
| Max drawdown | -31,0% | -34,7% |
| Trade | 308 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2016-04-19 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (96,9% investito, resto in liquidità a tasso zero). Rendimento annuo 15,8%, Sharpe 0,88, max drawdown -33,8%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, ear:WSM, ear:RS, ear:CSL, ear:LII, ear:TTC, ear:SNA, ear:MKSI, ear:OC, ear:DCI, ear:GGG, ear:NDSN, ear:JKHY, ear:MANH, ear:POOL, ear:WST, ear:TXRH, ear:DPZ, ear:CHE, ear:EXPO, ear:ROL, ear:FDS, ear:MSA, ear:AOS, ear:ATR, ear:BMI, ear:CBSH, ear:CW, ear:EME, ear:EXP, ear:FIX, ear:GATX, ear:ITT, ear:KNX, ear:LECO, ear:LSTR, ear:MUSA, ear:NEU, ear:ORI, ear:RLI, ear:SCI, ear:SEIC, ear:THO, ear:UFPI, ear:WSO, ear:WTS, ear:WWD (i simboli con ^ sono solo segnali); storia comune dal 2013-08-19. Esposizione lorda media 0,97, rotazione annua 13,02 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1275 | 954 | 555 |
| Media netta per seduta (pb) | 7,79 | 4,11 | 11,25 |
| Sharpe strategia | 1,23 | 0,53 | 0,92 |
| Sharpe confronto | 0,86 | 0,71 | 1,21 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"ribilancio": 5, "soglia": 1.0, "fonte": "ear", "primi": 5}`, Sharpe su tutta la storia 0,92.
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da 0,88 a 0,93.
- Sottoperiodi (strategia / confronto): 2013-2018 1,40 / 1,49; 2018-2022 0,51 / 0,62; 2022-2026 1,08 / 0,94.
- Costi doppi: Sharpe fuori campione 0,69 (con i costi normali 0,87).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 137,34 pb per unità scambiata (la scheda ne usa 15 pb, margine 9,2 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 1,00 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 0,2% l'anno dal 2016-04-22, con circa 65,1 ordini l'anno a 2,19 €. SPY tenuto fa 12,4%, SPY a pari rischio 14,7%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è 0,07. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,89.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

