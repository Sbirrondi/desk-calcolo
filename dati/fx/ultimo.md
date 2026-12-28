# Cambi, carry e scenari del 2026-12-28

Numeri dal codice (`desk fx`): cambi di riferimento BCE, tassi €STR (BCE), SOFR (FRED o Fed di New York), tassi ufficiali (BRI), posizionamento CFTC (Traders in Financial Futures), quote Polymarket, book dal pacchetto. Le idee sono regole fisse da vagliare: le probabilità le mette l'analista FX.

## Per il brief

- **FX**: euro/dollaro 1,0695 (-2,5% in 20 s., carry -1,51 pp); euro/yen 173,21 (-0,9% in 20 s., carry n.d.); euro/franco 0,9249 (+1,1% in 20 s., carry n.d.); euro/sterlina 0,8372 (-0,0% in 20 s., carry n.d.); differenziale 2a USA-euro 1,83 pp (+0,23 pp in 20 g).
- **Idee e scenari FX** (da vagliare): BCE 04/2: prezzato tassi fermi 94%, sorpresa falco → euro su contro tutte.

## Coppie contro euro

| Coppia | Data | Cambio | 20 sedute | 60 sedute | Range 1 anno | Vol 3m | Tasso euro | Tasso valuta | Carry euro−valuta | Carry/vol |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| EURUSD | 2026-12-24 | 1,0695 | -2,5% | -5,3% | 1,0678–1,1974 (1%) | 5,2% | 2,71% | 4,22% (FRED 2026-12-24) | -1,51 pp | -0,29 |
| EURJPY | 2026-12-24 | 173,21 | -0,9% | -3,0% | 172,65–187,72 (4%) | 5,9% | 2,71% | n.d.% | n.d. | n.d. |
| EURGBP | 2026-12-24 | 0,8372 | -0,0% | -1,9% | 0,8329–0,8763 (10%) | 2,8% | 2,71% | n.d.% | n.d. | n.d. |
| EURCHF | 2026-12-24 | 0,9249 | +1,1% | -2,0% | 0,9008–0,9478 (51%) | 5,9% | 2,71% | n.d.% | n.d. | n.d. |
| EURAUD | 2026-12-24 | 1,6412 | -0,8% | +1,0% | 1,5830–1,7583 (33%) | 6,9% | 2,71% | n.d.% | n.d. | n.d. |
| EURCAD | 2026-12-24 | 1,5362 | -1,6% | -4,5% | 1,5345–1,6316 (2%) | 4,7% | 2,71% | n.d.% | n.d. | n.d. |

Fonte dei cambi: BCE.

Differenziale a 2 anni USA meno euro AAA: **1,83 pp** al 2026-12-22 (+0,23 pp in 20 giorni; fonte FRED e BCE).

## Posizionamento CFTC (fondi a leva, futures contro dollaro)

| Valuta | Settimana | Netto (contratti) | % open interest | Variazione | Percentile | Gestori (netto) | Stato |
|---|---|---:|---:|---:|---:|---:|---|
| EUR | 2026-12-21 | -80.125 | -9,4% | 0,0 pp | 1° | 247.123 | affollato corto |
| JPY | 2026-12-21 | -18.220 | -4,9% | 2,5 pp | 74° | -28.439 | normale |
| GBP | 2026-12-21 | -1.667 | -0,7% | -2,8 pp | 4° | -35.780 | affollato corto |
| CHF | 2026-12-21 | -13.175 | -13,0% | -0,1 pp | 19° | -29.092 | normale |
| AUD | 2026-12-21 | 21.363 | 7,1% | 0,1 pp | 65° | -79.864 | normale |
| CAD | 2026-12-21 | -52.897 | -16,8% | 2,3 pp | 74° | -98.872 | normale |

## Idee di scenario (regole del codice, da vagliare)

- Nessuna coppia passa le regole oggi.

## Scenari delle banche centrali

- **BCE** 2027-02-04: prezzato tassi fermi al 94%; sorpresa più probabile rialzo 25 pb al 6% (da falco): euro su contro tutte; mossa tipica ±0,31% (mediana EURUSD nei giorni BCE dal 2022).

## Il cambio sul book

- Book non disponibile nel pacchetto.

## Carry dei benchmark contro carry del broker

Costo in % del nozionale (carry contro più commissioni) a 1, 3 e 6 mesi, a pronti col broker e col micro future; tra parentesi di quanti punti il costo da solo abbassa la probabilità di chiudere in guadagno di un'idea tipo. **persa** = almeno 3 punti: direzione persa in partenza su quello strumento.

| Coppia | Verso | Carry benchmark | Carry broker | A pronti 1m / 3m / 6m | Future | Future 1m / 3m / 6m |
|---|---|---:|---:|---|---|---|
| EURUSD | euro lungo | -1,51 pp | -3,51 pp | -0,31% (-8) **persa** / -0,90% (-11) **persa** / -1,77% (-10) **persa** | M6E | -0,13% (-4) **persa** / -0,39% (-5) **persa** / -0,77% (-4) **persa** |
| EURUSD | euro corto | +1,51 pp | -0,49 pp | -0,06% (-2) / -0,14% (-2) / -0,27% (-1) | M6E | +0,12% (+3) / +0,36% (+4) / +0,74% (+3) |

Carry col broker nel caso migliore (saldi sopra le soglie senza interessi); il conto preciso per le idee nuove è nel blocco «Da un conto UE». Fonti: tariffe IBKR lette il 22/12/2026; tassi dei benchmark del desk.

## Un solo micro future su un conto piccolo

Pacchetto minimo di micro future CME per coppia (per gli incroci 1 M6E più l'altra valuta contro dollaro), margine iniziale stimato, perdita a 2 ATR (ATR stimato = 1,6 deviazioni giornaliere dalla volatilità a 3 mesi) e allo stop tipico delle idee (1,5 deviazioni mensili).

| Coppia | Contratti | Nozionale | Non pareggiato | Margine | Perdita a 2 ATR | Allo stop tipico |
|---|---|---:|---:|---:|---:|---:|
| EURUSD | 1 M6E | 12.500 € | +0 € | 238 € | 131 € | 281 € |
| EURJPY | 1 M6E + 2 MJY | 12.500 € | +1.933 € | 871 € | 169 € | 340 € |
| EURGBP | 1 M6E + 2 M6B | 12.500 € | +2.431 € | 622 € | 95 € | 175 € |
| EURCHF | 1 M6E + 1 MSF | 12.500 € | +1.015 € | 645 € | 160 € | 331 € |
| EURAUD | 1 M6E + 2 M6A | 12.500 € | -314 € | 635 € | 176 € | 375 € |
| EURCAD | 1 M6E + 2 MCD | 12.500 € | +519 € | 419 € | 123 € | 258 € |

Margini di mantenimento CME da una tabella di un broker letta il 22/12/2026 (senza data): verificarli su IBKR prima di usarli. Il pezzo non pareggiato degli incroci è esposto a euro/dollaro.

## Fonti non disponibili oggi
- BRI (tassi ufficiali): HTTPError: HTTP Error 503: Service Unavailable
- CBPOL_GB: assente nella risposta BRI
- CBPOL_JP: assente nella risposta BRI
- CBPOL_CH: assente nella risposta BRI
- CBPOL_AU: assente nella risposta BRI
- CBPOL_CA: assente nella risposta BRI
