# Comprare l'azione dai diritti di opzione, quando costano meno dell'azione
Famiglia: strategia · 23/12/2026 · Claude (fucina delle idee) · Stato: scartata (23/12: tiene fermi i soldi senza poter vendere, non adatta a un conto piccolo; nessuna prova storica e nessun registro)

## In una riga
Durante un aumento di capitale i diritti si vendono in fretta e a volte costano meno del loro valore: chi li compra ed esercita
ottiene l'azione a sconto. Succede in una minoranza dei casi e lo sconto può sparire prima della consegna: si misura, non si compra ancora.

## Cosa si dice online
- **Studi.** Verdú, Carchano e Ruiz ([RIBAF 2025](https://roderic.uv.es/bitstreams/418dc39a-29db-47c3-9590-f49ae2d415a1/download)): 2.583 aumenti in 27 paesi, 2000-2020.
  Tolto il 2% di costi, la media è +50% ma la **mediana è −2,3%**: pochi casi enormi, forse titoli poco scambiati, fanno la media.
- **Stampa.** Il 24/11 [La mia finanza](https://www.lamiafinanza.it/2026/11/juventus-vola-in-borsa-con-i-diritti-a-58-da-vendere-entro-domani-cosa-devono-fare-gli-azionisti/)
  faceva il conto sulla Juventus: 1,216 € passando dai diritti contro 1,308 € dell'azione, avvertendo che è una foto e non un guadagno sicuro.
- **Risparmiatori.** Gli articoli trovati spiegano ai soci entro quando vendere i diritti, non come comprarli. Sui forum non ho trovato una discussione utile.
- **Dove siamo diversi.** Lo studio copre lo sconto vendendo allo scoperto l'azione, spesso impossibile durante un aumento. Noi misuriamo cosa resta a chi compra e basta.

## L'idea
Prezzo via diritti = prezzo di sottoscrizione + diritti necessari per un'azione × prezzo del diritto. Scarto = azione ÷ prezzo via diritti − 1.

**Perché può esistere.** Chi non vuole versare altri soldi deve vendere i diritti entro pochi giorni o li perde. Chi farebbe l'arbitraggio
deve prendere in prestito l'azione. Con 1.000 € bastano pochi scambi, mentre un fondo muoverebbe il prezzo.

**Due domande separate, scritte prima di raccogliere i casi:**

**A. Quanto perde l'azione mentre si aspetta la consegna? (si può misurare subito)**
Se dopo la fine dei diritti l'azione scende in media quanto lo sconto, il vantaggio non esiste. Bastano i prezzi dell'azione e le date degli aumenti passati, non i
prezzi dei diritti. Misura: rendimento dell'azione meno quello dell'indice del paese, dalla chiusura della penultima seduta dei diritti all'apertura del primo giorno in cui
le azioni nuove sono vendibili, su **tutti** gli aumenti trovati in Italia, Francia, Germania, Spagna e Paesi Bassi. Minimo 50 casi, società fallite o tolte dal listino comprese.

**B. Lo sconto si può davvero comprare? (registro da gennaio)**
1. **Universo:** aumenti a pagamento con diritti quotati a Milano, Parigi, Francoforte, Amsterdam o Madrid, in euro; società oltre 100 M€.
2. **Lettura:** una sola, alle 15:00 della penultima seduta dei diritti. Si scrivono ora, prezzo in vendita del diritto, prezzo in acquisto dell'azione e quantità disponibili.
   Almeno 20.000 € di diritti già scambiati fino a quell'ora.
3. **Entrata in simulato:** scarto di almeno il 5% **dopo** le commissioni, sottoscrizione sotto il prezzo dell'azione, consegna annunciata entro 15 sedute (se poi ritarda, il caso resta),
   diritti regolati prima della scadenza del broker per aderire.
4. **Uscita:** apertura del primo giorno in cui le azioni nuove sono vendibili.
5. **Taglia:** 1.000 € in tutto. Tra esercizio e consegna **non si può mettere uno stop**: se l'azione dimezza si perde circa metà della somma.
6. **Si registrano tutti gli aumenti**, anche quelli senza sconto.

**Una variante sola.** Il motore `desk backtest` non può esaminarla: mancano i prezzi storici dei diritti, quindi qui non c'è un blocco `backtest`.

## Numeri (fonte e data per ognuno)
| Caso | Via diritti | Azione | Scarto lordo | Com'è finita |
|---|---:|---:|---:|---|
| Juventus, chiusura 23/11/2026 (sottoscrizione 0,96 €, 2 diritti a 0,128 €) | 1,216 € | 1,308 € | +7,6% | [azioni consegnate la sera dell'1/12](https://www.ftaonline.com/juventus-fissati-i-termini-e-le-condizioni-dell-aumento-di-capitale-nuove-azioni-offerte-a-0-96-euro-1794556682.html), [1,37 € il 2/12](https://www.soldionline.it/notizie/azioni-italia/borsa-italiana-commento-giornata-2-dicembre-2026): +12,7%, di cui +4,7% per il rialzo dell'azione |
| Atari, 23/3/2022 (0,164 €, 4 diritti a 0,0039 €; dallo studio) | 0,180 € | 0,207 € | +15,4% | venduta a 0,1865 €: l'azione ha perso il 10%, resta +3,8% |

- **Sono due esempi scelti da altri perché interessanti, non una prova**, e nessuno dei due rispetta la regola: il 23/11 era la terzultima seduta, e Atari valeva meno di 100 M€.
  Le chiusure Juventus potrebbero non essere dello stesso minuto: a un'ora di distanza l'errore tipico è circa 1 punto, a un giorno circa 3.
- **Quanto spesso** (stesso studio, scarto medio positivo dopo il 2% di costi, **non** almeno il 5%): Italia 37 aumenti su 100, Francia 34% di 155, Germania 26% di 39, Spagna 24% di 49.
- **Costi:** due ordini a Milano 5,44 € su 1.000 €, lo 0,54% ([IBKR non fa pagare le operazioni societarie](https://www.interactivebrokers.co.uk/en/pricing/other-fees.php)). Su Juventus 76 € di scarto, 70 € dopo le commissioni e prima delle tasse.
- **Rischio di attesa:** con volatilità al 50% annuo (ipotesi), l'oscillazione tipica è 89 € in 8 sedute e 122 € in 15: più dello sconto.
- **Quanti casi servono** per riconoscere un vantaggio vero 8 volte su 10: da 26 a 49 con il 5% netto, da 53 a 99 con il 3,5%.
- **Quanto ci vuole:** nello studio quei quattro paesi fanno 343 aumenti in 21 anni, circa 16 l'anno. Con gli sconti grandi in minoranza, 30 entrate richiedono **almeno 6 anni**.
  Per questo la domanda A, che usa il passato, viene prima e può chiudere l'idea in fretta.

Conti: oscillazione tipica = 50% × √(sedute ÷ 252); casi = ((2 + 0,84) × oscillazione ÷ scarto netto)², soglia t = 2 e probabilità 80%.

### Primi casi da registrare
| Società | Diritti in borsa | Ruolo |
|---|---|---|
| Iberdrola, azioni gratuite al posto del dividendo | [12-25/1/2027, azioni nuove dal 3/2](https://www.iberdrola.com/accionistas-inversores/accionistas/dividendos-iberdrola-retribucion-flexible/calendario) | prova del metodo di lettura, fuori dal conteggio |
| ACS, stessa formula | [non ancora pubblicato](https://www.estrategiasdeinversion.com/actualidad/noticias/bolsa-espana/dos-gigantes-del-ibex-35-preparan-sus-dividendos-n-979717), pagamento atteso a inizio febbraio | prova del metodo, fuori dal conteggio |
| Nexans, 1,5 Mrd€ | dopo l'assemblea del 28/1, senza data | caso vero |
| BFF Bank, 304 M€ | da metà aprile | caso vero |

Nexans e BFF sono già seguite in `analisi/claude/2026-12-23-eventi-forzati.md`, da dove vengono date e importi.

## Cosa la smentirebbe
- **Non si può fare:** IBKR non lascia comprare o esercitare i diritti a un privato italiano. Chiude tutto subito.
- **Lo sconto è un compenso per il calo (A):** su almeno 50 aumenti passati l'azione perde in media il 5% o più contro l'indice durante l'attesa. Se perde meno, l'idea resta aperta ma non è dimostrata.
- **Lo sconto non c'è (B):** meno di 4 dei primi 20 aumenti veri arrivano al 5%. È un filtro grezzo: se la frequenza vera fosse il 30%, sbaglierebbe circa una volta su dieci.
- **Scadenza:** revisione il 31/12/2028. Con meno di 30 entrate l'esito è «non conclusivo», non «funziona». Nessun'altra soglia da provare.

## Critico e quant
- **Critico:** regge con modifiche, solo come registro simulato; stima circa il 15% (giudizio suo) che superi l'esame finale. Ha corretto l'uscita di Juventus, tolto Eramet perché misurava un'altra finestra e chiesto di tenere fuori Iberdrola e ACS.
- **Quant:** i conti tornano; ha corretto il numero di casi e i tempi, e ha proposto di separare le domande A e B. Non ha potuto verificare i dati dello studio.

