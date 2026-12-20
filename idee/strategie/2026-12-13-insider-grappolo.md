# Acquisti a grappolo degli insider su banche regionali e medie USA
Famiglia: strategia · 13/12/2026 · Claude (team quant) · Stato: fuori dal campionato finché l'archivio SEC si ferma a fine trimestre (da rivedere: Sharpe 0,60 contro 0,72, drawdown -33% contro -40%, dal 2017; universo di oggi)

## In una riga
Si compra un titolo quando almeno 2 (o 3) dirigenti o consiglieri diversi lo comprano sul mercato con soldi propri
nell'arco di 30 giorni, e lo si tiene 1-3 mesi.

## Cosa si dice online
Gli acquisti degli insider anticipano i rendimenti (Seyhun 1986; Lakonishok e Lee 2001), soprattutto quelli
«opportunistici» e a grappolo (Cohen, Malloy e Pomorski 2012; Alldredge e Blank 2019: i grappoli rendono circa il
doppio degli acquisti isolati). È il segnale del sensore insider del desk, qui misurato sulla storia SEC dal 2006.

## L'idea
Universo: 16 banche regionali (Comerica, Synovus, Pinnacle e Webster tolte: fusioni del 2025-26, storico interrotto o ripartito; dove gli acquisti degli insider sono frequenti) e 30 medie USA; serie `insider:<TICKER>`
dall'archivio SEC (`dati/storici/`, data di deposito, si usa dal giorno dopo). Regola `insider_grappolo`, pesi
uguali tra i titoli scelti, liquidità se nessuno; costi 15 pb. Limiti dichiarati: universo di oggi (sopravvivenza),
l'archivio SEC esce a trimestre chiuso (ora fino al 31/3/2026), nel paper servirebbe il sensore giornaliero Form 4.

```backtest
universo: [KEY, CFG, FITB, HBAN, RF, ZION, WAL, EWBC, FHN, BOKF, CFR, ONB, UMBF, FNB, VLY, ASB, WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, "insider:KEY", "insider:CFG", "insider:FITB", "insider:HBAN", "insider:RF", "insider:ZION", "insider:WAL", "insider:EWBC", "insider:FHN", "insider:BOKF", "insider:CFR", "insider:ONB", "insider:UMBF", "insider:FNB", "insider:VLY", "insider:ASB", "insider:WSM", "insider:RS", "insider:CSL", "insider:LII", "insider:TTC", "insider:SNA", "insider:MKSI", "insider:OC", "insider:DCI", "insider:GGG", "insider:NDSN", "insider:JKHY", "insider:MANH", "insider:POOL", "insider:WST", "insider:TXRH", "insider:DPZ", "insider:CHE", "insider:EXPO", "insider:ROL", "insider:FDS", "insider:MSA", "insider:AOS", "insider:ATR", "insider:BMI", "insider:CBSH", "insider:CW", "insider:EME", "insider:EXP", "insider:FIX"]
regola: insider_grappolo
prove:
  minimo: [2, 3]
  tenuta: [21, 63]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe (soglie del motore)
Sharpe non vicino ai 46 titoli a pesi uguali o drawdown non migliore.

## Backtest (2026-12-13, `desk backtest`)

**Verdetto: DA RIVEDERE** · Sharpe deflazionato 0,90 sotto 0,95 (può essere fortuna); Sharpe 0,60 sotto quello del confronto (0,72) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 14,2% | 14,7% |
| Volatilità annua | 28,8% | 22,9% |
| Sharpe | 0,60 | 0,72 |
| Max drawdown | -33,2% | -39,9% |
| Trade | 46 | 1 |
| Esposizione | 74,7% | 100,0% |

Periodo fuori campione 2017-01-13 → 2026-04-08 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,90 su 4 tentativi. Costi 15 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 11,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo KEY, CFG, FITB, HBAN, RF, ZION, WAL, EWBC, FHN, BOKF, CFR, ONB, UMBF, FNB, VLY, ASB, WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, insider:KEY, insider:CFG, insider:FITB, insider:HBAN, insider:RF, insider:ZION, insider:WAL, insider:EWBC, insider:FHN, insider:BOKF, insider:CFR, insider:ONB, insider:UMBF, insider:FNB, insider:VLY, insider:ASB, insider:WSM, insider:RS, insider:CSL, insider:LII, insider:TTC, insider:SNA, insider:MKSI, insider:OC, insider:DCI, insider:GGG, insider:NDSN, insider:JKHY, insider:MANH, insider:POOL, insider:WST, insider:TXRH, insider:DPZ, insider:CHE, insider:EXPO, insider:ROL, insider:FDS, insider:MSA, insider:AOS, insider:ATR, insider:BMI, insider:CBSH, insider:CW, insider:EME, insider:EXP, insider:FIX (i simboli con ^ sono solo segnali); storia comune dal 2014-09-24. Esposizione lorda media 0,75, rotazione annua 6,67 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
