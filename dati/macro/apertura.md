# Apertura macro del 2027-01-01

Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del 2027-01-01), BCE Data Portal, Polymarket (sensori alternativi), calendario ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).

- **Mappa**: crescita in miglioramento; inflazione attesa stabile; condizioni finanziarie larghe; dollaro più forte.
- **Tassi**: Fed 4,00-4,25%, BCE depositi 2,75%, Treasury 2a 4,83% (-0,03 pp in 20 g), Treasury 10a 5,06% (-0,01 pp in 20 g), euro AAA 2a 3,03% (-0,05 pp in 20 g), euro AAA 10a 3,34% (-0,01 pp in 20 g), differenziale 10a USA-euro 1,72 pp.
- **Curva 10-2**: USA +0,23 pp (positiva, ferma, +0,01 pp in 20 g); area euro +0,31 pp (positiva, ferma, +0,04 pp in 20 g).
- **Cambi**: euro/dollaro 1,0585 (-2,24% in 20 g), euro/franco 0,92 (+0,24% in 20 g), euro/yen 172,11 (-0,86% in 20 g), dollaro ampio +1,02% in 20 g.
- **Banche centrali**: nessuna decisione nei prossimi 14 giorni; poi Banca del Giappone ven 22/1, Fed mer 27/1, BCE gio 4/2.

## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)

- **crescita**: in miglioramento (sorprese dei dati USA +1 su 1 (ultimi 45 giorni))
- **inflazione attesa**: stabile (breakeven 5 anni 2,22% (+0,07 pp in 20 giorni))
- **condizioni finanziarie**: larghe (semaforo distensione: condizioni finanziarie larghe (NFCI -0.46))
- **dollaro**: più forte (dollaro ampio +1,0% in 20 giorni; euro/dollaro -2,2%)

## Tassi e curve

| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Fed funds, limite basso (%) | FRED | 2026-12-31 | 4,00 | +0,00 pp | +0,25 pp |
| Fed funds, limite alto (%) | FRED | 2026-12-31 | 4,25 | +0,00 pp | +0,25 pp |
| BCE, tasso sui depositi (%) | BCE | 2027-01-01 | 2,75 | +0,00 pp | +0,25 pp |
| €STR (%) | BCE | 2026-12-30 | 2,70 | +0,00 pp | +0,26 pp |
| Treasury 2 anni (%) | FRED | 2026-12-30 | 4,83 | -0,03 pp | -0,03 pp |
| Treasury 10 anni (%) | FRED | 2026-12-30 | 5,06 | +0,03 pp | -0,01 pp |
| Treasury 30 anni (%) | FRED | 2026-12-30 | 5,47 | +0,05 pp | +0,05 pp |
| Curva euro AAA 2 anni (%) | BCE | 2026-12-29 | 3,03 | +0,03 pp | -0,05 pp |
| Curva euro AAA 10 anni (%) | BCE | 2026-12-29 | 3,34 | +0,06 pp | -0,01 pp |
| Curva euro AAA 30 anni (%) | BCE | 2026-12-29 | 3,73 | +0,07 pp | +0,07 pp |
| Inclinazione 10-2 anni (pp) | FRED | 2026-12-31 | 0,23 | +0,04 pp | +0,01 pp |
| Inclinazione euro 10-2 anni (pp) | BCE | 2026-12-29 | 0,31 | +0,03 pp | +0,04 pp |
| Differenziale 10 anni USA meno euro (pp) | FRED e BCE | 2026-12-29 | 1,72 | -0,03 pp | -0,00 pp |

## Cambi

| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Euro/dollaro | BCE | 2026-12-31 | 1,0585 | -1,03% | -2,24% |
| Euro/franco | BCE | 2026-12-31 | 0,9209 | -0,43% | +0,24% |
| Euro/yen | BCE | 2026-12-31 | 172,11 | -0,64% | -0,86% |
| Euro/sterlina | BCE | 2026-12-31 | 0,8330 | -0,50% | -0,12% |
| Dollaro ampio pesato (indice) | FRED | 2026-12-24 | 125,38 | -0,41 punti | +1,27 punti |

## Prossime decisioni delle banche centrali

- **Banca del Giappone** ven 22/1, mattina (ora non fissa) (tra 21 giorni): nessun mercato Polymarket liquido
- **Fed** mer 27/1, ore 20:00 (tra 26 giorni): nessun mercato Polymarket liquido
- **BCE** gio 4/2, ore 14:15 (tra 34 giorni): tassi fermi 90%, rialzo 25 pb 7%, taglio 50+ pb 1%, rialzo 50+ pb 1%
- **Banca d'Inghilterra** gio 4/2, ore 13:00 (tra 34 giorni): nessun mercato Polymarket liquido
