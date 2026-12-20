# Acquisti opportunistici degli insider su banche regionali e medie USA
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: scartata (Sharpe -0,04, 56 trade: filtrare gli acquisti opportunistici non aiuta su questo universo)

## In una riga
Come gli acquisti a grappolo (Sharpe 0,60 contro 0,72), ma contando solo gli acquisti «opportunistici»: quelli di chi
compra ogni anno ma non sempre nello stesso mese, cioè quando ha un motivo.

## Cosa si dice online
Cohen, Malloy e Pomorski («Decoding Inside Information», JF 2012): gli acquisti di routine (stesso mese per 3 anni di
fila) non predicono nulla; un portafoglio sugli opportunistici rende circa 0,8% al mese in più. Sono classificabili
solo gli insider con acquisti in ciascuno dei 3 anni precedenti: sull'archivio SEC 50.602 acquisti su 385.597, dal 2009.
Limiti dichiarati: l'archivio ha solo gli acquisti (lo studio usa anche le vendite per classificare); universo di oggi
(bias di sopravvivenza); archivio fermo a fine trimestre, quindi fuori dal campionato come il grappolo.

## L'idea
Stessa regola e stesso universo del grappolo, con `fonte: insideropp`: lungo per 21 o 63 sedute sui titoli dove
almeno 1 o 2 insider opportunisti hanno comprato nei 30 giorni prima. Costi 15 pb.

```backtest
universo: [KEY, CFG, FITB, HBAN, RF, ZION, WAL, EWBC, FHN, BOKF, CFR, ONB, UMBF, FNB, VLY, ASB, WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, "insideropp:KEY", "insideropp:CFG", "insideropp:FITB", "insideropp:HBAN", "insideropp:RF", "insideropp:ZION", "insideropp:WAL", "insideropp:EWBC", "insideropp:FHN", "insideropp:BOKF", "insideropp:CFR", "insideropp:ONB", "insideropp:UMBF", "insideropp:FNB", "insideropp:VLY", "insideropp:ASB", "insideropp:WSM", "insideropp:RS", "insideropp:CSL", "insideropp:LII", "insideropp:TTC", "insideropp:SNA", "insideropp:MKSI", "insideropp:OC", "insideropp:DCI", "insideropp:GGG", "insideropp:NDSN", "insideropp:JKHY", "insideropp:MANH", "insideropp:POOL", "insideropp:WST", "insideropp:TXRH", "insideropp:DPZ", "insideropp:CHE", "insideropp:EXPO", "insideropp:ROL", "insideropp:FDS", "insideropp:MSA", "insideropp:AOS", "insideropp:ATR", "insideropp:BMI", "insideropp:CBSH", "insideropp:CW", "insideropp:EME", "insideropp:EXP", "insideropp:FIX"]
regola: insider_grappolo
parametri: {fonte: insideropp}
prove:
  minimo: [1, 2]
  tenuta: [21, 63]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Sharpe non migliore del grappolo con tutti gli acquisti (0,60) o non vicino ai pesi uguali.

## Backtest (2026-12-14, `desk backtest`)

**Verdetto: BOCCIATA** · Sharpe fuori campione -0,04 sotto 0,50; Sharpe deflazionato 0,29 sotto 0,95 (può essere fortuna); Sharpe -0,04 sotto quello del confronto (0,72) meno 0,10; drawdown non migliore del confronto.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | -5,8% | 14,7% |
| Volatilità annua | 30,4% | 22,9% |
| Sharpe | -0,04 | 0,72 |
| Max drawdown | -54,3% | -39,9% |
| Trade | 56 | 1 |
| Esposizione | 71,5% | 100,0% |

Periodo fuori campione 2017-01-13 → 2026-04-08 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,29 su 4 tentativi. Costi 15 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 11,9 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo KEY, CFG, FITB, HBAN, RF, ZION, WAL, EWBC, FHN, BOKF, CFR, ONB, UMBF, FNB, VLY, ASB, WSM, RS, CSL, LII, TTC, SNA, MKSI, OC, DCI, GGG, NDSN, JKHY, MANH, POOL, WST, TXRH, DPZ, CHE, EXPO, ROL, FDS, MSA, AOS, ATR, BMI, CBSH, CW, EME, EXP, FIX, insideropp:KEY, insideropp:CFG, insideropp:FITB, insideropp:HBAN, insideropp:RF, insideropp:ZION, insideropp:WAL, insideropp:EWBC, insideropp:FHN, insideropp:BOKF, insideropp:CFR, insideropp:ONB, insideropp:UMBF, insideropp:FNB, insideropp:VLY, insideropp:ASB, insideropp:WSM, insideropp:RS, insideropp:CSL, insideropp:LII, insideropp:TTC, insideropp:SNA, insideropp:MKSI, insideropp:OC, insideropp:DCI, insideropp:GGG, insideropp:NDSN, insideropp:JKHY, insideropp:MANH, insideropp:POOL, insideropp:WST, insideropp:TXRH, insideropp:DPZ, insideropp:CHE, insideropp:EXPO, insideropp:ROL, insideropp:FDS, insideropp:MSA, insideropp:AOS, insideropp:ATR, insideropp:BMI, insideropp:CBSH, insideropp:CW, insideropp:EME, insideropp:EXP, insideropp:FIX (i simboli con ^ sono solo segnali); storia comune dal 2014-09-24. Esposizione lorda media 0,72, rotazione annua 10,40 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.
