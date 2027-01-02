# Cambi, carry e scenari del 2027-01-02

Numeri dal codice (`desk fx`): cambi di riferimento BCE, tassi €STR (BCE), SOFR (FRED o Fed di New York), tassi ufficiali (BRI), posizionamento CFTC (Traders in Financial Futures), quote Polymarket, book dal pacchetto. Le idee sono regole fisse da vagliare: le probabilità le mette l'analista FX.

## Per il brief

- **FX** (cambi BCE del 31/12): euro/dollaro 1,0585 (-2,5% in 20 s., carry -1,50 pp); euro/yen 172,11 (-1,8% in 20 s., carry n.d.); euro/franco 0,9209 (-0,1% in 20 s., carry n.d.); euro/sterlina 0,8330 (-0,1% in 20 s., carry n.d.); differenziale 2a USA-euro 1,80 pp (+0,02 pp in 20 g).
- **Idee e scenari FX** (da vagliare): BCE 04/2: prezzato tassi fermi 92%, sorpresa falco → euro su contro tutte.

## Coppie contro euro

| Coppia | Data | Cambio | 20 sedute | 60 sedute | Range 1 anno | Vol 3m | Tasso euro | Tasso valuta | Carry euro−valuta | Carry/vol |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| EURUSD | 2026-12-31 | 1,0585 | -2,5% | -5,3% | 1,0585–1,1974 (0%) | 5,1% | 2,70% | 4,20% (FRED 2026-12-30) | -1,50 pp | -0,29 |
| EURJPY | 2026-12-31 | 172,11 | -1,8% | -2,7% | 172,11–187,72 (0%) | 5,9% | 2,70% | n.d.% | n.d. | n.d. |
| EURGBP | 2026-12-31 | 0,8330 | -0,1% | -1,6% | 0,8329–0,8763 (0%) | 2,7% | 2,70% | n.d.% | n.d. | n.d. |
| EURCHF | 2026-12-31 | 0,9209 | -0,1% | -1,1% | 0,9008–0,9478 (43%) | 4,9% | 2,70% | n.d.% | n.d. | n.d. |
| EURAUD | 2026-12-31 | 1,6330 | -0,3% | +1,6% | 1,5830–1,7508 (30%) | 6,7% | 2,70% | n.d.% | n.d. | n.d. |
| EURCAD | 2026-12-31 | 1,5278 | -1,3% | -4,1% | 1,5278–1,6316 (0%) | 4,5% | 2,70% | n.d.% | n.d. | n.d. |

Fonte dei cambi: BCE.

Differenziale a 2 anni USA meno euro AAA: **1,80 pp** al 2026-12-29 (+0,02 pp in 20 giorni; fonte FRED e BCE).

## Posizionamento CFTC (fondi a leva, futures contro dollaro)

| Valuta | Settimana | Netto (contratti) | % open interest | Variazione | Percentile | Gestori (netto) | Stato |
|---|---|---:|---:|---:|---:|---:|---|
| EUR | 2026-12-28 | -84.354 | -9,8% | -0,4 pp | 1° | 238.972 | affollato corto |
| JPY | 2026-12-28 | -40.599 | -10,9% | -6,0 pp | 58° | -29.329 | normale |
| GBP | 2026-12-28 | -4.347 | -1,7% | -1,0 pp | 3° | -23.517 | affollato corto |
| CHF | 2026-12-28 | -15.137 | -15,4% | -2,4 pp | 12° | -26.131 | normale |
| AUD | 2026-12-28 | 22.614 | 7,6% | 0,5 pp | 66° | -83.602 | normale |
| CAD | 2026-12-28 | -58.220 | -18,1% | -1,3 pp | 67° | -98.647 | normale |

## Idee di scenario (regole del codice, da vagliare)

- Nessuna coppia passa le regole oggi.

## Scenari delle banche centrali

- **BCE** 2027-02-04: prezzato tassi fermi al 92%; sorpresa più probabile rialzo 25 pb al 8% (da falco): euro su contro tutte; mossa tipica ±0,31% (mediana EURUSD nei giorni BCE dal 2022).

## Il cambio sul book

- Book non disponibile nel pacchetto.

## Carry dei benchmark contro carry del broker

Costo in % del nozionale (carry contro più commissioni) a 1, 3 e 6 mesi, a pronti col broker e col micro future; tra parentesi di quanti punti il costo da solo abbassa la probabilità di chiudere in guadagno di un'idea tipo. **persa** = almeno 3 punti: direzione persa in partenza su quello strumento.

| Coppia | Verso | Carry benchmark | Carry broker | A pronti 1m / 3m / 6m | Future | Future 1m / 3m / 6m |
|---|---|---:|---:|---|---|---|
| EURUSD | euro lungo | -1,50 pp | -3,50 pp | -0,31% (-8) **persa** / -0,90% (-11) **persa** / -1,77% (-10) **persa** | M6E | -0,13% (-4) **persa** / -0,39% (-5) **persa** / -0,77% (-4) **persa** |
| EURUSD | euro corto | +1,50 pp | -0,50 pp | -0,06% (-2) / -0,14% (-2) / -0,27% (-1) | M6E | +0,12% (+3) / +0,36% (+4) / +0,73% (+3) |

Carry col broker nel caso migliore (saldi sopra le soglie senza interessi); il conto preciso per le idee nuove è nel blocco «Da un conto UE». Fonti: tariffe IBKR lette il 22/12/2026; tassi dei benchmark del desk.

## Un solo micro future su un conto piccolo

Pacchetto minimo di micro future CME per coppia (per gli incroci 1 M6E più l'altra valuta contro dollaro), margine iniziale stimato, perdita a 2 ATR (ATR stimato = 1,6 deviazioni giornaliere dalla volatilità a 3 mesi) e allo stop tipico delle idee (1,5 deviazioni mensili).

| Coppia | Contratti | Nozionale | Non pareggiato | Margine | Perdita a 2 ATR | Allo stop tipico |
|---|---|---:|---:|---:|---:|---:|
| EURUSD | 1 M6E | 12.500 € | +0 € | 240 € | 129 € | 277 € |
| EURJPY | 1 M6E + 2 MJY | 12.500 € | +2.026 € | 880 € | 169 € | 340 € |
| EURGBP | 1 M6E + 2 M6B | 12.500 € | +2.506 € | 629 € | 93 € | 170 € |
| EURCHF | 1 M6E + 1 MSF | 12.500 € | +1.074 € | 652 € | 134 € | 274 € |
| EURAUD | 1 M6E + 2 M6A | 12.500 € | -253 € | 641 € | 172 € | 366 € |
| EURCAD | 1 M6E + 2 MCD | 12.500 € | +591 € | 423 € | 120 € | 252 € |

Margini di mantenimento CME da una tabella di un broker letta il 22/12/2026 (senza data): verificarli su IBKR prima di usarli. Il pezzo non pareggiato degli incroci è esposto a euro/dollaro.

## Fonti non disponibili oggi
- BRI (tassi ufficiali): HTTPError: HTTP Error 503: Service Unavailable
- CBPOL_GB: assente nella risposta BRI
- CBPOL_JP: assente nella risposta BRI
- CBPOL_CH: assente nella risposta BRI
- CBPOL_AU: assente nella risposta BRI
- CBPOL_CA: assente nella risposta BRI
