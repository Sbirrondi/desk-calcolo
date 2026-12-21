# Deriva dopo i conti solo quando conti e prezzo sono d'accordo (doppia sorpresa)
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: fuori gara dal 21/12 (doppione di «deriva utili medie usa», correlazione 0,86 tra le curve: in campionato resta la migliore della famiglia). Prima: da rivedere (robustezza del 21/12 non esaminabile: i dati SEC non arrivano nel repo pubblico; promossa dal motore senza margine: Sharpe 0,70 contro 0,76, drawdown -26% contro -35%; rendimento 12,6% contro 16,3%: la conferma del prezzo toglie rischio ma anche rendimento)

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

## Backtest (2026-12-21, `desk backtest`)

**Verdetto: BOCCIATA** · solo 0 trade fuori campione (minimo 30); Sharpe fuori campione n.d. sotto 0,50; Sharpe deflazionato n.d. sotto 0,95 (può essere fortuna); Sharpe n.d. sotto quello del confronto (0,76) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 2,4% | 16,3% |
| Volatilità annua | 0,1% | 19,3% |
| Sharpe | n.d. | 0,76 |
| Max drawdown | -0,0% | -34,7% |
| Trade | 0 | 1 |
| Esposizione | 0,0% | 100,0% |

Periodo fuori campione 2016-04-19 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato n.d. su 2 tentativi. Costi 15 bps per cambio. Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (0,0% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 2,4%, Sharpe n.d., max drawdown -0,0%. Il drawdown della strategia è uguale. Il confronto è diagnostico e non cambia il verdetto.

Universo WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, sue:WSM, sue:RS, sue:CSL, sue:LII, sue:TTC, sue:SNA, sue:MKSI, sue:OC, sue:DCI, sue:GGG, sue:NDSN, sue:JKHY, sue:MANH, sue:POOL, sue:WST, sue:TXRH, sue:DPZ, sue:CHE, sue:EXPO, sue:ROL, sue:FDS, sue:MSA, sue:AOS, sue:ATR, sue:BMI, sue:CBSH, sue:CW, sue:EME, sue:EXP, sue:FIX, sue:GATX, sue:ITT, sue:KNX, sue:LECO, sue:LSTR, sue:MUSA, sue:NEU, sue:ORI, sue:RLI, sue:SCI, sue:SEIC, sue:THO, sue:UFPI, sue:WSO, sue:WTS, sue:WWD, ear:WSM, ear:RS, ear:CSL, ear:LII, ear:TTC, ear:SNA, ear:MKSI, ear:OC, ear:DCI, ear:GGG, ear:NDSN, ear:JKHY, ear:MANH, ear:POOL, ear:WST, ear:TXRH, ear:DPZ, ear:CHE, ear:EXPO, ear:ROL, ear:FDS, ear:MSA, ear:AOS, ear:ATR, ear:BMI, ear:CBSH, ear:CW, ear:EME, ear:EXP, ear:FIX, ear:GATX, ear:ITT, ear:KNX, ear:LECO, ear:LSTR, ear:MUSA, ear:NEU, ear:ORI, ear:RLI, ear:SCI, ear:SEIC, ear:THO, ear:UFPI, ear:WSO, ear:WTS, ear:WWD (i simboli con ^ sono solo segnali); storia comune dal 2013-08-19. Esposizione lorda media 0,00, rotazione annua 0,00 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Avvisi sui dati: WSM: SUE non disponibile (HTTPError), mai comprato; RS: SUE non disponibile (HTTPError), mai comprato; CSL: SUE non disponibile (HTTPError), mai comprato; LII: SUE non disponibile (HTTPError), mai comprato; TTC: SUE non disponibile (HTTPError), mai comprato; SNA: SUE non disponibile (HTTPError), mai comprato; MKSI: SUE non disponibile (HTTPError), mai comprato; OC: SUE non disponibile (HTTPError), mai comprato; DCI: SUE non disponibile (HTTPError), mai comprato; GGG: SUE non disponibile (HTTPError), mai comprato; NDSN: SUE non disponibile (HTTPError), mai comprato; JKHY: SUE non disponibile (HTTPError), mai comprato; MANH: SUE non disponibile (HTTPError), mai comprato; POOL: SUE non disponibile (HTTPError), mai comprato; WST: SUE non disponibile (HTTPError), mai comprato; TXRH: SUE non disponibile (HTTPError), mai comprato; DPZ: SUE non disponibile (HTTPError), mai comprato; CHE: SUE non disponibile (HTTPError), mai comprato; EXPO: SUE non disponibile (HTTPError), mai comprato; ROL: SUE non disponibile (HTTPError), mai comprato; FDS: SUE non disponibile (HTTPError), mai comprato; MSA: SUE non disponibile (HTTPError), mai comprato; AOS: SUE non disponibile (HTTPError), mai comprato; ATR: SUE non disponibile (HTTPError), mai comprato; BMI: SUE non disponibile (HTTPError), mai comprato; CBSH: SUE non disponibile (HTTPError), mai comprato; CW: SUE non disponibile (HTTPError), mai comprato; EME: SUE non disponibile (HTTPError), mai comprato; EXP: SUE non disponibile (HTTPError), mai comprato; FIX: SUE non disponibile (HTTPError), mai comprato; GATX: SUE non disponibile (HTTPError), mai comprato; ITT: SUE non disponibile (HTTPError), mai comprato; KNX: SUE non disponibile (HTTPError), mai comprato; LECO: SUE non disponibile (HTTPError), mai comprato; LSTR: SUE non disponibile (HTTPError), mai comprato; MUSA: SUE non disponibile (HTTPError), mai comprato; NEU: SUE non disponibile (HTTPError), mai comprato; ORI: SUE non disponibile (HTTPError), mai comprato; RLI: SUE non disponibile (HTTPError), mai comprato; SCI: SUE non disponibile (HTTPError), mai comprato; SEIC: SUE non disponibile (HTTPError), mai comprato; THO: SUE non disponibile (HTTPError), mai comprato; UFPI: SUE non disponibile (HTTPError), mai comprato; WSO: SUE non disponibile (HTTPError), mai comprato; WTS: SUE non disponibile (HTTPError), mai comprato; WWD: SUE non disponibile (HTTPError), mai comprato. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1275 | 954 | 555 |
| Media netta per seduta (pb) | 0,96 | 0,89 | 0,91 |
| Sharpe strategia | n.d. | n.d. | n.d. |
| Sharpe confronto | 0,69 | 0,58 | 1,13 |
| Esito sullo Sharpe | n.d. | n.d. | n.d. |

Storico settimanale ricostruito al 2026-12-21, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
