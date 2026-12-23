# Cambi, carry e scenari del 2026-12-23

Numeri dal codice (`desk fx`): cambi di riferimento BCE, tassi €STR (BCE), SOFR (FRED o Fed di New York), tassi ufficiali (BRI), posizionamento CFTC (Traders in Financial Futures), quote Polymarket, book dal pacchetto. Le idee sono regole fisse da vagliare: le probabilità le mette l'analista FX.

## Per il brief

- **FX**: euro/dollaro 1,0690 (-2,5% in 20 s., carry -1,72 pp); euro/yen 172,84 (-0,9% in 20 s., carry n.d.); euro/franco 0,9247 (+0,7% in 20 s., carry n.d.); euro/sterlina 0,8361 (-0,1% in 20 s., carry n.d.); differenziale 2a USA-euro 1,86 pp (+0,25 pp in 20 g).
- **Idee e scenari FX** (da vagliare): BCE 04/2: prezzato tassi fermi 92%, sorpresa falco → euro su contro tutte.

## Coppie contro euro

| Coppia | Data | Cambio | 20 sedute | 60 sedute | Range 1 anno | Vol 3m | Tasso euro | Tasso valuta | Carry euro−valuta | Carry/vol |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| EURUSD | 2026-12-22 | 1,0690 | -2,5% | -5,9% | 1,0690–1,1974 (0%) | 5,2% | 2,45% | 4,17% (FRED 2026-12-21) | -1,72 pp | -0,33 |
| EURJPY | 2026-12-22 | 172,84 | -0,9% | -3,1% | 172,65–187,72 (1%) | 6,1% | 2,45% | n.d.% | n.d. | n.d. |
| EURGBP | 2026-12-22 | 0,8361 | -0,1% | -2,5% | 0,8329–0,8763 (7%) | 2,8% | 2,45% | n.d.% | n.d. | n.d. |
| EURCHF | 2026-12-22 | 0,9247 | +0,7% | -2,3% | 0,9008–0,9478 (51%) | 6,0% | 2,45% | n.d.% | n.d. | n.d. |
| EURAUD | 2026-12-22 | 1,6458 | -0,3% | +1,5% | 1,5830–1,7607 (35%) | 6,9% | 2,45% | n.d.% | n.d. | n.d. |
| EURCAD | 2026-12-22 | 1,5345 | -2,3% | -4,7% | 1,5345–1,6316 (0%) | 4,8% | 2,45% | n.d.% | n.d. | n.d. |

Fonte dei cambi: BCE.

Differenziale a 2 anni USA meno euro AAA: **1,86 pp** al 2026-12-21 (+0,25 pp in 20 giorni; fonte FRED e BCE).

## Posizionamento CFTC (fondi a leva, futures contro dollaro)

| Valuta | Settimana | Netto (contratti) | % open interest | Variazione | Percentile | Gestori (netto) | Stato |
|---|---|---:|---:|---:|---:|---:|---|
| EUR | 2026-12-16 | -79.224 | -9,4% | -1,8 pp | 1° | 241.819 | affollato corto |
| JPY | 2026-12-16 | -27.749 | -7,4% | -3,0 pp | 68° | -32.872 | normale |
| GBP | 2026-12-16 | 5.188 | 2,1% | 4,0 pp | 7° | -36.213 | affollato corto |
| CHF | 2026-12-16 | -12.750 | -12,9% | -3,7 pp | 19° | -28.308 | normale |
| AUD | 2026-12-16 | 20.437 | 7,0% | 3,8 pp | 65° | -70.396 | normale |
| CAD | 2026-12-16 | -57.168 | -19,1% | -1,1 pp | 59° | -83.782 | normale |

## Idee di scenario (regole del codice, da vagliare)

- Nessuna coppia passa le regole oggi.

## Scenari delle banche centrali

- **BCE** 2027-02-04: prezzato tassi fermi al 92%; sorpresa più probabile rialzo 25 pb al 5% (da falco): euro su contro tutte; mossa tipica ±0,33% (una deviazione giornaliera di EURUSD (vol a 3 mesi)).

## Il cambio sul book

- Book non disponibile nel pacchetto.

## Carry dei benchmark contro carry del broker

Costo in % del nozionale (carry contro più commissioni) a 1, 3 e 6 mesi, a pronti col broker e col micro future; tra parentesi di quanti punti il costo da solo abbassa la probabilità di chiudere in guadagno di un'idea tipo. **persa** = almeno 3 punti: direzione persa in partenza su quello strumento.

| Coppia | Verso | Carry benchmark | Carry broker | A pronti 1m / 3m / 6m | Future | Future 1m / 3m / 6m |
|---|---|---:|---:|---|---|---|
| EURUSD | euro lungo | -1,72 pp | -3,72 pp | -0,33% (-9) **persa** / -0,95% (-12) **persa** / -1,88% (-11) **persa** | M6E | -0,15% (-4) **persa** / -0,44% (-5) **persa** / -0,88% (-5) **persa** |
| EURUSD | euro corto | +1,72 pp | -0,28 pp | -0,04% (-1) / -0,09% (-1) / -0,16% (-1) | M6E | +0,14% (+4) / +0,42% (+5) / +0,84% (+4) |

Carry col broker nel caso migliore (saldi sopra le soglie senza interessi); il conto preciso per le idee nuove è nel blocco «Da un conto UE». Fonti: tariffe IBKR lette il 22/12/2026; tassi dei benchmark del desk.

## Un solo micro future su un conto piccolo

Pacchetto minimo di micro future CME per coppia (per gli incroci 1 M6E più l'altra valuta contro dollaro), margine iniziale stimato, perdita a 2 ATR (ATR stimato = 1,6 deviazioni giornaliere dalla volatilità a 3 mesi) e allo stop tipico delle idee (1,5 deviazioni mensili).

| Coppia | Contratti | Nozionale | Non pareggiato | Margine | Perdita a 2 ATR | Allo stop tipico |
|---|---|---:|---:|---:|---:|---:|
| EURUSD | 1 M6E | 12.500 € | +0 € | 238 € | 132 € | 284 € |
| EURJPY | 1 M6E + 2 MJY | 12.500 € | +1.964 € | 872 € | 173 € | 349 € |
| EURGBP | 1 M6E + 2 M6B | 12.500 € | +2.450 € | 623 € | 97 € | 178 € |
| EURCHF | 1 M6E + 1 MSF | 12.500 € | +1.018 € | 645 € | 162 € | 336 € |
| EURAUD | 1 M6E + 2 M6A | 12.500 € | -348 € | 635 € | 177 € | 375 € |
| EURCAD | 1 M6E + 2 MCD | 12.500 € | +534 € | 419 € | 126 € | 265 € |

Margini di mantenimento CME da una tabella di un broker letta il 22/12/2026 (senza data): verificarli su IBKR prima di usarli. Il pezzo non pareggiato degli incroci è esposto a euro/dollaro.

## Fonti non disponibili oggi
- BRI (tassi ufficiali): HTTPError: HTTP Error 503: Service Unavailable
- CBPOL_GB: assente nella risposta BRI
- CBPOL_JP: assente nella risposta BRI
- CBPOL_CH: assente nella risposta BRI
- CBPOL_AU: assente nella risposta BRI
- CBPOL_CA: assente nella risposta BRI
