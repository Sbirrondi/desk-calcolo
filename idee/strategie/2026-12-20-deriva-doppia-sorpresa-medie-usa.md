# Deriva dopo i conti solo quando conti e prezzo sono d'accordo (doppia sorpresa)
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: da rivedere (promossa dal motore senza margine: Sharpe 0,70 contro 0,76, drawdown -26% contro -35%; rendimento 12,6% contro 16,3%: la conferma del prezzo toglie rischio ma anche rendimento)

## In una riga
Sulle stesse 46 medie aziende USA dei giri precedenti, compra le 5-8 con la sorpresa più alta, ma un titolo conta per la
più debole tra la sorpresa dei conti (SUE, dai bilanci SEC) e la reazione del prezzo all'annuncio (EAR).

## Perché la riprovo, e cosa cambia
- Due versioni «da rivedere»: SUE 0,92 contro 0,89 dei pesi uguali (13/12) e EAR 0,81 (14/12). Nessuna delle due batte il
  paniere con margine.
- La letteratura dice che la deriva è più forte quando le due sorprese vanno nella stessa direzione (Chan, Jegadeesh e
  Lakonishok 1996; Brandt, Kishore, Santa-Clara e Venkatachalam 2008, «Earnings announcements are full of surprises»).
  Una sorpresa sui conti che il mercato non premia spesso è di bassa qualità (una tantum, tasse); una reazione forte senza
  sorpresa sui conti spesso è guida o notizia, che si riassorbe.
- Codice nuovo (PR 182): `deriva_utili(fonte="sue+ear")` usa il minimo delle due sorprese per i lunghi.
- Più la liquidità remunerata (`fred:DTB3`): con soglia 0,5 la regola resta a volte senza titoli.

## Regole
- Ogni 5 sedute: per ogni titolo la più debole tra SUE ed EAR (entrambe standardizzate sulle ultime 8 osservazioni,
  valide 63 sedute dopo l'annuncio); lunghi i `primi` con valore sopra 0,5, pesi uguali; il resto in liquidità.
- Varianti: `primi` 5 e 8 (le stesse dei giri precedenti). Costi 15 punti base.

```backtest
universo: [WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, "sue:WSM", "sue:RS", "sue:CSL", "sue:LII", "sue:TTC", "sue:SNA", "sue:MKSI", "sue:OC", "sue:DCI", "sue:GGG", "sue:NDSN", "sue:JKHY", "sue:MANH", "sue:POOL", "sue:WST", "sue:TXRH", "sue:DPZ", "sue:CHE", "sue:EXPO", "sue:ROL", "sue:FDS", "sue:MSA", "sue:AOS", "sue:ATR", "sue:BMI", "sue:CBSH", "sue:CW", "sue:EME", "sue:EXP", "sue:FIX", "sue:GATX", "sue:ITT", "sue:KNX", "sue:LECO", "sue:LSTR", "sue:MUSA", "sue:NEU", "sue:ORI", "sue:RLI", "sue:SCI", "sue:SEIC", "sue:THO", "sue:UFPI", "sue:WSO", "sue:WTS", "sue:WWD", "ear:WSM", "ear:RS", "ear:CSL", "ear:LII", "ear:TTC", "ear:SNA", "ear:MKSI", "ear:OC", "ear:DCI", "ear:GGG", "ear:NDSN", "ear:JKHY", "ear:MANH", "ear:POOL", "ear:WST", "ear:TXRH", "ear:DPZ", "ear:CHE", "ear:EXPO", "ear:ROL", "ear:FDS", "ear:MSA", "ear:AOS", "ear:ATR", "ear:BMI", "ear:CBSH", "ear:CW", "ear:EME", "ear:EXP", "ear:FIX", "ear:GATX", "ear:ITT", "ear:KNX", "ear:LECO", "ear:LSTR", "ear:MUSA", "ear:NEU", "ear:ORI", "ear:RLI", "ear:SCI", "ear:SEIC", "ear:THO", "ear:UFPI", "ear:WSO", "ear:WTS", "ear:WWD"]
regola: deriva_utili
parametri: {ribilancio: 5, soglia: 0.5, fonte: "sue+ear"}
prove:
  primi: [5, 8]
direzione: long
costi_bps: 15
liquidita: fred:DTB3
dal: 2010-06-01
```

## Cosa la smentirebbe
- Sharpe fuori campione non sopra quello della sola SUE (0,92): allora la conferma del prezzo non aggiunge nulla.
- Universo scelto nel 2026 (bias di sopravvivenza dichiarato, uguale ai giri precedenti: il confronto è sullo stesso universo).

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 12,6% | 16,3% |
| Volatilità annua | 15,3% | 19,3% |
| Sharpe | 0,70 | 0,76 |
| Max drawdown | -26,4% | -34,7% |
| Trade | 314 | 1 |
| Esposizione | 98,6% | 100,0% |

Periodo fuori campione 2016-04-19 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,99 su 2 tentativi. Costi 15 bps per cambio. Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (76,6% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 13,3%, Sharpe 0,76, max drawdown -27,4%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, sue:WSM, sue:RS, sue:CSL, sue:LII, sue:TTC, sue:SNA, sue:MKSI, sue:OC, sue:DCI, sue:GGG, sue:NDSN, sue:JKHY, sue:MANH, sue:POOL, sue:WST, sue:TXRH, sue:DPZ, sue:CHE, sue:EXPO, sue:ROL, sue:FDS, sue:MSA, sue:AOS, sue:ATR, sue:BMI, sue:CBSH, sue:CW, sue:EME, sue:EXP, sue:FIX, sue:GATX, sue:ITT, sue:KNX, sue:LECO, sue:LSTR, sue:MUSA, sue:NEU, sue:ORI, sue:RLI, sue:SCI, sue:SEIC, sue:THO, sue:UFPI, sue:WSO, sue:WTS, sue:WWD, ear:WSM, ear:RS, ear:CSL, ear:LII, ear:TTC, ear:SNA, ear:MKSI, ear:OC, ear:DCI, ear:GGG, ear:NDSN, ear:JKHY, ear:MANH, ear:POOL, ear:WST, ear:TXRH, ear:DPZ, ear:CHE, ear:EXPO, ear:ROL, ear:FDS, ear:MSA, ear:AOS, ear:ATR, ear:BMI, ear:CBSH, ear:CW, ear:EME, ear:EXP, ear:FIX, ear:GATX, ear:ITT, ear:KNX, ear:LECO, ear:LSTR, ear:MUSA, ear:NEU, ear:ORI, ear:RLI, ear:SCI, ear:SEIC, ear:THO, ear:UFPI, ear:WSO, ear:WTS, ear:WWD (i simboli con ^ sono solo segnali); storia comune dal 2013-08-19. Esposizione lorda media 0,77, rotazione annua 8,61 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1275 | 954 | 555 |
| Media netta per seduta (pb) | 5,07 | 3,29 | 8,67 |
| Sharpe strategia | 0,82 | 0,43 | 0,90 |
| Sharpe confronto | 0,69 | 0,58 | 1,13 |
| Esito sullo Sharpe | favorevole | debole | debole |

**Sharpe favorevole solo in rialzo.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.

## Robustezza (2026-12-21, `desk robustezza`)

**Esito: FRAGILE** · solo 0 sottoperiodi su 3 con Sharpe positivo; con i costi doppi lo Sharpe fuori campione è n.d.

- Parametri della scelta finale: `{"ribilancio": 5, "soglia": 0.5, "fonte": "sue+ear", "primi": 8}`, Sharpe su tutta la storia n.d..
- Parametri vicini (±25% gli interi, ±10% i decimali, 6 prove): Sharpe da n.d. a n.d..
- Sottoperiodi (strategia / confronto): 2013-2018 n.d. / 1,47; 2018-2022 n.d. / 0,57; 2022-2026 n.d. / 0,70.
- Costi doppi: Sharpe fuori campione n.d. (con i costi normali n.d.).
- Costo di pareggio: nessuno scambio fuori campione.
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: n.d. (informativo: il verdetto usa i tentativi del file).
