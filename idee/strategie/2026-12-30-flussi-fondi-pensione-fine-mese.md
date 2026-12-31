# Comprare la borsa a fine mese quando è rimasta indietro: ha funzionato fino al 2019, dal 2020 non si vede più
Famiglia: strategia · 30/12/2026 · Claude (fucina delle idee) · Stato: da rivedere (supera le soglie scritte prima, ma il guadagno è tutto prima del 2020: si segue solo su carta; rivista da critico e quant)

## In una riga
A fine mese i fondi con pesi fissi, per esempio 60% azioni e 40% obbligazioni, ricomprano ciò che è sceso. Chi comprava l'S&P 500 quattro giorni prima, solo nei mesi in cui era
rimasto indietro rispetto ai Treasury, ha guadagnato in media l'1,04% a operazione in 23 anni. Dal 2020 però quei mesi rendono come gli altri, sia negli USA sia in Europa.
**Da replicare: non ancora.**

## Cosa si dice online
- **Banche.** Il 15/12 Goldman Sachs stimava 63 miliardi di dollari di acquisti di azioni USA dai fondi pensione entro fine anno. Dopo il rimbalzo di dicembre la stima è scesa a circa **12 miliardi**
  ([Longbridge, 30/12](https://longbridge.com/en/news/310022565)). JPMorgan parlava di 140 miliardi in tutto il mondo, quasi tutti entro la settimana del 21/12
  ([24/7 Wall St, 18/12](https://247wallst.com/investing/2026/12/18/140-billion-of-stock-buying-could-be-coming-before-year-end-jpmorgan-says/)).
- **Folla.** Molti siti e newsletter ripetono ancora la cifra di 63 miliardi. Una newsletter avverte che è un flusso, non una tesi, e che finisce il 31/12
  ([Cardano Capital, 21/12](https://cardanocapital.substack.com/p/pension-fund-rebalancing-how-why)). Su Reddit e StockTwits non ho trovato discussioni utili.
- **Studi.** Harvey, Mazzoleni e Melone ([NBER 33554](https://www.nber.org/papers/w33554), dati 1997-2023): dopo un segnale di una deviazione standard l'S&P 500 si muove di circa 0,17% il giorno dopo, e la strategia ha Sharpe 1,11.
  Una spiegazione concorrente è il bisogno di contanti di fine mese ([Etula e altri, 2020](https://acris.aalto.fi/ws/portalfiles/portal/40965155/hhz054.pdf)). In media le anomalie pubblicate perdono il
  58% del rendimento ([McLean e Pontiff, 2016](https://rpc.cfainstitute.org/research/cfa-digest/2016/06/does-academic-research-destroy-stock-return-predictability-digest-summary)).
- **Dove siamo diversi.** Chi cita lo studio si ferma alla media di 25 anni. Noi abbiamo separato gli anni dopo i dati degli autori e aggiunto l'Europa.

## L'idea
Alla chiusura della quintultima seduta del mese si guarda chi ha reso di più nel mese, azioni o titoli di Stato a 7-10 anni. Se le azioni sono indietro si compra l'indice e si vende alla chiusura
dell'ultima seduta: quattro giorni, 4-5 volte l'anno. **Perché può esistere:** chi ha pesi fissi deve comprare a una data nota, qualunque sia il prezzo. **Perché può sparire:** la data la conoscono tutti.

## Numeri (fonte e data per ognuno)
SPY e IEF dal 12/2003 al 29/12/2026 (Yahoo Finance, repo pubblico); EXSA.DE (STOXX Europe 600) e IBCM.DE (titoli di Stato euro) dal 12/2008 al 30/12/2026 (Yahoo, corsa 52745723347 di `desk-calcolo`). Rendimento
lordo dei quattro giorni; t della differenza fra i due gruppi.

| Periodo | USA: mesi indietro | USA: altri mesi | Differenza (t) | Europa: mesi indietro | Europa: altri mesi | Differenza (t) |
|---|---:|---:|---:|---:|---:|---:|
| Tutto | +1,04% (106) | −0,03% (170) | +1,06 (3,4) | +0,71% (80) | −0,16% (135) | +0,87 (3,0) |
| Dopo i dati degli autori (17/3/2023) | +0,63% (17) | +0,28% (28) | +0,35 (0,7) | +0,61% (17) | +0,05% (28) | +0,56 (1,4) |
| Fino al 2019 | +1,33% (77) | −0,14% (116) | +1,47 (4,0) | +1,15% (51) | −0,33% (81) | +1,48 (4,3) |
| **Dal 2020** | **+0,26% (29)** | **+0,21% (54)** | **+0,04 (0,1)** | **−0,07% (29)** | **+0,09% (54)** | **−0,16 (−0,3)** |

Fra parentesi il numero di mesi. Il taglio al 2020 è stato scelto **dopo** aver visto i dati: è un forte sospetto, non una prova. Europa e USA si muovono insieme, quindi non sono due conferme separate.

- **Le soglie scritte prima sono superate**, quelle USA e quella europea. Non bastano: la condizione «guadagno positivo dopo il 2023» era troppo facile, perché 17 mesi presi a caso fra quei 45 la
  superano nel 66% dei casi (quant). La borsa saliva comunque.
- **È davvero la fine del mese.** Spostando la stessa finestra in altre 20 posizioni del mese, quella giusta è la prima fino al 2023 e solo la dodicesima dopo (quant).
- **La causa non è dimostrata.** La regola «compra se la borsa è scesa nel mese» funziona altrettanto bene (quant). Può essere un rimbalzo o il bisogno di contanti di fine mese, non i fondi pensione.
- **La strategia completa degli autori** (azioni contro Treasury, ogni giorno) ha Sharpe netto 1,28 fino al 17/3/2023, 0,52 dopo e −0,39 dal 2025.
- **Quanto vale.** Con 1.000 € per operazione e costi dello 0,30%: negli USA 34 € l'anno su tutto il periodo e 15 € dopo marzo 2023, prima delle imposte. Il solo 2008 vale il 42% del totale (quant).
- **Esecuzione.** Gli ETF europei sull'S&P chiudono ore prima di New York: comprando all'apertura USA del giorno dopo si perde circa un quinto del guadagno. Sullo STOXX 600 il problema non c'è.

**Oggi.** Al 24/12, quintultima seduta, l'S&P 500 era avanti sui Treasury di circa 1,6 punti da inizio mese, dividendi compresi: la regola **non compra**, mentre molti titoli parlano ancora di miliardi in arrivo. Dal 24 al 29/12 SPY ha perso lo 0,5%.

## Cosa la smentirebbe
Si chiude se al 31/12/2027 la differenza USA dal 17/3/2023 è sotto 0,30 punti. Diventa replicabile solo se per quella data ha t di almeno 2 negli USA e resta positiva in Europa: servirebbero circa 0,85 punti,
quindi è poco probabile (stima del critico). Regola congelata: nessuna variante.

## Regola e soglie, scritte prima dei dati (30/12/2026, commit `e21912a7` delle 12:55)
**Già visto prima di scrivere:** i risultati degli autori ([Harvey, Mazzoleni, Melone, NBER 33554](https://www.nber.org/papers/w33554), dati 10/9/1997 - 17/3/2023:
Sharpe 1,11 per la strategia azioni contro Treasury) e il titolo di una replica su SPY e TLT. Nessun calcolo nostro.

**Dati:** SPY e IEF (Treasury 7-10 anni), chiusure rettificate dal 1/12/2003 (`dati/backtest/nucleo_giornaliero.csv` del repo pubblico), solo giorni di borsa aperta a New York;
ultimi giorni da `dati/mercato/chiusure.json`.

**Segnale.** Un portafoglio finto 60% SPY e 40% IEF si lascia andare alla deriva. Lo scarto è il peso delle azioni meno 60%.
- *A soglia:* per ogni banda da 0 a 2,5 punti, passo 0,1, se lo scarto supera la banda vale lo scarto e il portafoglio torna a 60/40, altrimenti vale zero. Si fa la media delle 26 bande.
- *A calendario:* il portafoglio torna a 60/40 solo all'ultima seduta del mese.

**Prova A, la strategia degli autori.** Posizione su (SPY − IEF), decisa alla chiusura e tenuta fino a quella dopo: media di (−segnale a soglia / 1,5%) e del segnale a calendario, che vale
−segno(scarto) alle chiusure dalla quintultima alla penultima seduta del mese, +segno(scarto di quattro sedute prima) all'ultima, zero negli altri giorni. Costi: 0,01% per
gamba su ogni variazione di posizione (future).

**Prova B, la sola parte che il PM può copiare.** Alla chiusura della quintultima seduta del mese, se le azioni sono rimaste indietro nel mese (scarto a calendario negativo), si compra l'S&P 500 e si
vende alla chiusura dell'ultima seduta: quattro giorni. Nessuna obbligazione, nessuno short. Costi: 0,30% andata e ritorno su un ordine da 1.000 €.
Il confronto è con gli stessi quattro giorni dei mesi in cui le azioni erano avanti: la fine del mese è già nota per salire da sola.

**Soglie.**
- *Da replicare* solo se la prova B passa tutto: differenza fra i due gruppi con t ≥ 3; guadagno medio lordo ≥ 0,60% (due volte i costi); media netta positiva dopo il 17/3/2023, cioè dopo i
  dati degli autori.
- *In osservazione su carta* se la prova A dopo il 17/3/2023 ha Sharpe netto ≥ 0,5 **e** la prova B ha t ≥ 2 su tutto il periodo.
- Altrimenti si chiude, senza varianti per recuperarla. Il ritardo di una seduta, i trimestri e i periodi separati servono a spiegare, non a decidere.

**Aggiunta delle 12:56 (commit `e82f7080`), dopo aver visto le prove A e B sugli USA e prima di scaricare qualunque prezzo europeo.** La prova B passa le tre soglie, ma quasi tutto il guadagno viene dagli anni
degli autori. Serve un mercato diverso. *Prova C, conferma in Europa:* stessa regola della prova B, senza cambiare niente, con STOXX Europe 600 (EXSA.DE) e titoli di Stato euro 7-10 anni
(IBCM.DE; se la serie parte dopo il 2010 o ha buchi, IBCM.AS), chiusure rettificate di Yahoo, dalla prima data comune. *Conferma* solo se la differenza fra mesi «indietro» e «avanti» ha
t ≥ 2 e la media netta (0,30%) dei mesi «indietro» è positiva anche dopo il 17/3/2023. Se non conferma, l'idea non può essere «da replicare» e resta al massimo in osservazione su carta.

**Limiti.** L'IEF tiene Treasury a 7-10 anni, non il future degli autori. Segnale e acquisto usano la stessa chiusura. Sono tre prove in più nel conto del desk (A, B, C). Script e prezzi:
`fucina/2026-12-30-flussi-fine-mese/` nei file del progetto.

Questo materiale è ricerca, non un consiglio d'investimento.
