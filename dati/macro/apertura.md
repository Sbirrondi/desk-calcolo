# Apertura macro del 2026-12-24

Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del 2026-12-24), BCE Data Portal, Polymarket (sensori alternativi), calendario ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).

- **Mappa**: crescita in miglioramento; inflazione attesa stabile; condizioni finanziarie larghe; dollaro più forte.
- **Tassi**: Fed 4,00-4,25%, BCE depositi 2,75%, Treasury 2a 4,85% (+0,22 pp in 20 g), Treasury 10a 5,02% (+0,11 pp in 20 g), euro AAA 2a 3,00% (-0,02 pp in 20 g), euro AAA 10a 3,28% (-0,03 pp in 20 g), differenziale 10a USA-euro 1,74 pp.
- **Curva 10-2**: USA +0,17 pp (positiva, ferma, -0,07 pp in 20 g); area euro +0,28 pp (positiva, ferma, -0,01 pp in 20 g).
- **Cambi**: euro/dollaro 1,0678 (-2,35% in 20 g), euro/franco 0,92 (+1,81% in 20 g), euro/yen 172,73 (-0,86% in 20 g), dollaro ampio +1,85% in 20 g.
- **Banche centrali**: nessuna decisione nei prossimi 14 giorni; poi Banca del Giappone ven 22/1, Fed mer 27/1, BCE gio 4/2.

## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)

- **crescita**: in miglioramento (sorprese dei dati USA +1 su 1 (ultimi 45 giorni))
- **inflazione attesa**: stabile (breakeven 5 anni 2,18% (+0,05 pp in 20 giorni))
- **condizioni finanziarie**: larghe (semaforo distensione: condizioni finanziarie larghe (NFCI -0.44))
- **dollaro**: più forte (dollaro ampio +1,8% in 20 giorni; euro/dollaro -2,4%)

## Tassi e curve

| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Fed funds, limite basso (%) | FRED | 2026-12-23 | 4,00 | +0,00 pp | +0,25 pp |
| Fed funds, limite alto (%) | FRED | 2026-12-23 | 4,25 | +0,00 pp | +0,25 pp |
| BCE, tasso sui depositi (%) | BCE | 2026-12-24 | 2,75 | +0,25 pp | +0,25 pp |
| €STR (%) | BCE | 2026-12-22 | 2,45 | +0,00 pp | +0,00 pp |
| Treasury 2 anni (%) | FRED | 2026-12-22 | 4,85 | +0,18 pp | +0,22 pp |
| Treasury 10 anni (%) | FRED | 2026-12-22 | 5,02 | +0,18 pp | +0,11 pp |
| Treasury 30 anni (%) | FRED | 2026-12-22 | 5,41 | +0,17 pp | +0,11 pp |
| Curva euro AAA 2 anni (%) | BCE | 2026-12-22 | 3,00 | +0,08 pp | -0,02 pp |
| Curva euro AAA 10 anni (%) | BCE | 2026-12-22 | 3,28 | +0,12 pp | -0,03 pp |
| Curva euro AAA 30 anni (%) | BCE | 2026-12-22 | 3,67 | +0,10 pp | +0,06 pp |
| Inclinazione 10-2 anni (pp) | FRED | 2026-12-23 | 0,17 | -0,02 pp | -0,07 pp |
| Inclinazione euro 10-2 anni (pp) | BCE | 2026-12-22 | 0,28 | +0,04 pp | -0,01 pp |
| Differenziale 10 anni USA meno euro (pp) | FRED e BCE | 2026-12-22 | 1,74 | +0,06 pp | +0,14 pp |

## Cambi

| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Euro/dollaro | BCE | 2026-12-23 | 1,0678 | -0,24% | -2,35% |
| Euro/franco | BCE | 2026-12-23 | 0,9249 | -0,83% | +1,81% |
| Euro/yen | BCE | 2026-12-23 | 172,73 | -0,40% | -0,86% |
| Euro/sterlina | BCE | 2026-12-23 | 0,8367 | -0,26% | -0,07% |
| Dollaro ampio pesato (indice) | FRED | 2026-12-18 | 125,88 | +0,72 punti | +2,28 punti |

## Prossime decisioni delle banche centrali

- **Banca del Giappone** ven 22/1, mattina (ora non fissa) (tra 29 giorni): nessun mercato Polymarket liquido
- **Fed** mer 27/1, ore 20:00 (tra 34 giorni): nessun mercato Polymarket liquido
- **BCE** gio 4/2, ore 14:15 (tra 42 giorni): tassi fermi 93%, rialzo 25 pb 5%, taglio 25 pb 1%, taglio 50+ pb 0%
- **Banca d'Inghilterra** gio 4/2, ore 13:00 (tra 42 giorni): nessun mercato Polymarket liquido
