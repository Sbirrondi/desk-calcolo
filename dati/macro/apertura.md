# Apertura macro del 2026-12-31

Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del 2026-12-31), BCE Data Portal, Polymarket (sensori alternativi), calendario ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).

- **Mappa**: crescita in miglioramento; inflazione attesa stabile; condizioni finanziarie larghe; dollaro più forte.
- **Tassi**: Fed 4,00-4,25%, BCE depositi 2,75%, Treasury 2a 4,85% (+0,01 pp in 20 g), Treasury 10a 5,07% (+0,01 pp in 20 g), euro AAA 2a 3,03% (-0,05 pp in 20 g), euro AAA 10a 3,34% (-0,01 pp in 20 g), differenziale 10a USA-euro 1,73 pp.
- **Curva 10-2**: USA +0,23 pp (positiva, ferma, +0,02 pp in 20 g); area euro +0,31 pp (positiva, ferma, +0,04 pp in 20 g).
- **Cambi**: euro/dollaro 1,0597 (-2,39% in 20 g), euro/franco 0,92 (-0,14% in 20 g), euro/yen 172,23 (-1,68% in 20 g), dollaro ampio +1,02% in 20 g.
- **Banche centrali**: nessuna decisione nei prossimi 14 giorni; poi Banca del Giappone ven 22/1, Fed mer 27/1, BCE gio 4/2.

## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)

- **crescita**: in miglioramento (sorprese dei dati USA +1 su 1 (ultimi 45 giorni))
- **inflazione attesa**: stabile (breakeven 5 anni 2,15% (-0,04 pp in 20 giorni))
- **condizioni finanziarie**: larghe (semaforo distensione: condizioni finanziarie larghe (NFCI -0.46))
- **dollaro**: più forte (dollaro ampio +1,0% in 20 giorni; euro/dollaro -2,4%)

## Tassi e curve

| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Fed funds, limite basso (%) | FRED | 2026-12-30 | 4,00 | +0,00 pp | +0,25 pp |
| Fed funds, limite alto (%) | FRED | 2026-12-30 | 4,25 | +0,00 pp | +0,25 pp |
| BCE, tasso sui depositi (%) | BCE | 2026-12-31 | 2,75 | +0,00 pp | +0,25 pp |
| €STR (%) | BCE | 2026-12-29 | 2,70 | +0,25 pp | +0,25 pp |
| Treasury 2 anni (%) | FRED | 2026-12-29 | 4,85 | +0,00 pp | +0,01 pp |
| Treasury 10 anni (%) | FRED | 2026-12-29 | 5,07 | +0,05 pp | +0,01 pp |
| Treasury 30 anni (%) | FRED | 2026-12-29 | 5,46 | +0,05 pp | +0,05 pp |
| Curva euro AAA 2 anni (%) | BCE | 2026-12-29 | 3,03 | +0,03 pp | -0,05 pp |
| Curva euro AAA 10 anni (%) | BCE | 2026-12-29 | 3,34 | +0,06 pp | -0,01 pp |
| Curva euro AAA 30 anni (%) | BCE | 2026-12-29 | 3,73 | +0,07 pp | +0,07 pp |
| Inclinazione 10-2 anni (pp) | FRED | 2026-12-30 | 0,23 | +0,06 pp | +0,02 pp |
| Inclinazione euro 10-2 anni (pp) | BCE | 2026-12-29 | 0,31 | +0,03 pp | +0,04 pp |
| Differenziale 10 anni USA meno euro (pp) | FRED e BCE | 2026-12-29 | 1,73 | -0,01 pp | +0,02 pp |

## Cambi

| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Euro/dollaro | BCE | 2026-12-30 | 1,0597 | -0,76% | -2,39% |
| Euro/franco | BCE | 2026-12-30 | 0,9210 | -0,42% | -0,14% |
| Euro/yen | BCE | 2026-12-30 | 172,23 | -0,29% | -1,68% |
| Euro/sterlina | BCE | 2026-12-30 | 0,8345 | -0,27% | +0,08% |
| Dollaro ampio pesato (indice) | FRED | 2026-12-24 | 125,38 | -0,41 punti | +1,27 punti |

## Prossime decisioni delle banche centrali

- **Banca del Giappone** ven 22/1, mattina (ora non fissa) (tra 22 giorni): nessun mercato Polymarket liquido
- **Fed** mer 27/1, ore 20:00 (tra 27 giorni): nessun mercato Polymarket liquido
- **BCE** gio 4/2, ore 14:15 (tra 35 giorni): tassi fermi 87%, rialzo 25 pb 7%, rialzo 50+ pb 2%, taglio 50+ pb 1%
- **Banca d'Inghilterra** gio 4/2, ore 13:00 (tra 35 giorni): nessun mercato Polymarket liquido
