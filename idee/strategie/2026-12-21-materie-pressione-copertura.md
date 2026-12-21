# Materie prime dove i produttori si coprono più del solito

Famiglia: strategia · 21/12/2026 · Claude (team quant, 24° giro, B-140) · Stato: in esame

## In una riga
Ogni settimana si comprano gli ETF sulle materie prime i cui produttori, nei rapporti della CFTC, sono più corti
del solito: chi si copre paga un premio a chi gli prende il rischio.

## Cosa si dice online
- Teoria della «normal backwardation» (Keynes, Hicks) e pressione di copertura: de Roon, Nijman e Veld (Journal of
  Finance 2000) mostrano che i rendimenti dei future dipendono da quanto sono sbilanciati i commerciali; Basu e
  Miffre (Journal of Banking & Finance 37(7), 2013, «Capturing the risk premium of commodity futures: the role of
  hedging pressure») costruiscono portafogli lunghi-corti per classifica della pressione e trovano un premio
  significativo, più forte se si guarda alla pressione di entrambi i lati.
- Studi successivi (Fernandez-Perez, Frijns, Fuertes e Miffre, «Hedging pressure everywhere», 2018) lo ritrovano
  su altri mercati, ma il premio si è ridotto dopo il 2008 con l'arrivo dei fondi indicizzati sulle materie.
- Dati: rapporti COT Legacy della CFTC (soli future), archivi annuali gratuiti `deacot<anno>.zip`. Il desk li usa
  già per il posizionamento del mattino (B-060, B-120), mai in un backtest.

## Regole
- Pressione di copertura = (corti − lunghi) / (lunghi + corti) dei commerciali. Il dato è del martedì, esce il
  venerdì sera ora europea: nel backtest vale dal lunedì dopo.
- Ogni giorno la pressione di ciascun mercato si confronta con la sua storia (`finestra` sedute, z); si tengono a
  pesi uguali i `quanti` ETF con la z più alta. Senza corti: gli ETF short sulle materie costano troppo per un
  conto piccolo.
- Mercati (ETF → contratto CFTC): USO → WTI 067651, UNG → gas naturale 023651, GLD → oro 088691, SLV → argento
  084691, CPER → rame 085692, CORN → mais 002602, WEAT → frumento 001602, SOYB → soia 005602. Storia comune dal
  2011 (CPER e SOYB sono gli ultimi nati).
- Varianti: `quanti` 2 e 3, `finestra` 252 e 756 (1 e 3 anni). Costi 10 punti base (ETF meno liquidi).
- Taglia per il PM: 1.000 € sempre investiti; stop scritto −12% dal massimo (120 €).

```backtest
universo: [USO, UNG, GLD, SLV, CPER, CORN, WEAT, SOYB, "cot:067651", "cot:023651", "cot:088691", "cot:084691", "cot:085692", "cot:002602", "cot:001602", "cot:005602"]
regola: pressione_copertura
prove:
  quanti: [2, 3]
  finestra: [252, 756]
direzione: long
costi_bps: 10
dal: 2005-01-01
```

Il confronto del motore sono gli otto ETF a pesi uguali sempre investiti.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA: se scegliere tra le materie con la pressione dei produttori non batte il tenerle
  tutte, il premio non arriva fino agli ETF (che pagano il roll) o è sparito dopo il 2008.
- Avviso sui dati: gli archivi riportano la data di osservazione; nelle chiusure del governo USA (ottobre 2013,
  dicembre 2018-gennaio 2019) i rapporti sono usciti settimane dopo e il backtest li usa prima del possibile.
- 21/12: la prima corsa si è fermata sulla lettura di un archivio annuale (PR 308 la corregge); questa è la seconda.
