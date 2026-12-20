# Deriva dopo gli utili sulle aziende medie USA (SUE dalla SEC)
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: da rivedere (Sharpe 0,92 contro 0,89: nessun vantaggio netto)

## In una riga
La deriva dopo gli utili, scartata sulle 40 grandi aziende, provata su 46 aziende medie USA (indice S&P 400), dove
gli studi la trovano ancora perché le seguono meno analisti.

## Cosa si dice online
- La deriva è più forte nei titoli piccoli e poco seguiti (Bernard e Thomas 1989; Chordia, Goyal, Sadka, Sadka e
  Shivakumar, «Liquidity and the post-earnings-announcement drift», FAJ 2009). Martineau (2022) la dà per morta sulle
  grandi aziende, non sulle medie.
- **Bias di sopravvivenza dichiarato:** l'universo sono aziende medie di oggi, quotate da molti anni; quelle fallite
  o comprate mancano. Gonfia sia la strategia sia il confronto a pesi uguali, quindi conta la differenza, non il
  livello.

## L'idea
Ogni settimana: lunghi, a pesi uguali, sulle 5 o 8 con la SUE più alta (almeno 0,5), liquidità altrimenti. Costi 15 pb
(spread più larghi delle grandi aziende).

```backtest
universo: [WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, "sue:WSM", "sue:RS", "sue:CSL", "sue:LII", "sue:TTC", "sue:SNA", "sue:MKSI", "sue:OC", "sue:DCI", "sue:GGG", "sue:NDSN", "sue:JKHY", "sue:MANH", "sue:POOL", "sue:WST", "sue:TXRH", "sue:DPZ", "sue:CHE", "sue:EXPO", "sue:ROL", "sue:FDS", "sue:MSA", "sue:AOS", "sue:ATR", "sue:BMI", "sue:CBSH", "sue:CW", "sue:EME", "sue:EXP", "sue:FIX", "sue:GATX", "sue:ITT", "sue:KNX", "sue:LECO", "sue:LSTR", "sue:MUSA", "sue:NEU", "sue:ORI", "sue:RLI", "sue:SCI", "sue:SEIC", "sue:THO", "sue:UFPI", "sue:WSO", "sue:WTS", "sue:WWD"]
regola: deriva_utili
parametri: {ribilancio: 5, soglia: 0.5}
prove:
  primi: [5, 8]
direzione: long
costi_bps: 15
dal: 2010-06-01
```

## Cosa la smentirebbe
Sharpe non vicino ai pesi uguali delle stesse 46.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 19,7% | 16,5% |
| Volatilità annua | 22,1% | 19,3% |
| Sharpe | 0,92 | 0,89 |
| Max drawdown | -35,1% | -34,7% |
| Trade | 309 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2016-04-18 → 2026-12-11 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 2 tentativi. Costi 15 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 13,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, GATX, ITT, KNX, LECO, LSTR, MUSA, NEU, ORI, RLI, SCI, SEIC, THO, UFPI, WSO, WTS, WWD, sue:WSM, sue:RS, sue:CSL, sue:LII, sue:TTC, sue:SNA, sue:MKSI, sue:OC, sue:DCI, sue:GGG, sue:NDSN, sue:JKHY, sue:MANH, sue:POOL, sue:WST, sue:TXRH, sue:DPZ, sue:CHE, sue:EXPO, sue:ROL, sue:FDS, sue:MSA, sue:AOS, sue:ATR, sue:BMI, sue:CBSH, sue:CW, sue:EME, sue:EXP, sue:FIX, sue:GATX, sue:ITT, sue:KNX, sue:LECO, sue:LSTR, sue:MUSA, sue:NEU, sue:ORI, sue:RLI, sue:SCI, sue:SEIC, sue:THO, sue:UFPI, sue:WSO, sue:WTS, sue:WWD (i simboli con ^ sono solo segnali); storia comune dal 2013-08-19. Esposizione lorda media 0,99, rotazione annua 11,02 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
