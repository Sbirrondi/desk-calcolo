# Apertura macro del 2026-12-21

Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del 2026-12-21), BCE Data Portal, Polymarket (sensori alternativi), calendario ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).

- **Mappa**: crescita da leggere; inflazione attesa stabile; condizioni finanziarie neutre; dollaro più forte.
- **Tassi**: Fed 4,00-4,25%, BCE depositi 2,50%, Treasury 2a 4,81% (+0,18 pp in 20 g), Treasury 10a 4,98% (+0,06 pp in 20 g), euro AAA 2a 2,97% (-0,06 pp in 20 g), euro AAA 10a 3,24% (-0,12 pp in 20 g), differenziale 10a USA-euro 1,75 pp.
- **Curva 10-2**: USA +0,17 pp (positiva, ferma, -0,12 pp in 20 g); area euro +0,27 pp (positiva, ferma, -0,06 pp in 20 g).
- **Cambi**: euro/dollaro 1,0704 (-2,60% in 20 g), euro/franco 0,93 (+0,76% in 20 g), euro/yen 172,87 (-0,85% in 20 g), dollaro ampio +1,95% in 20 g.
- **Banche centrali**: nessuna decisione nei prossimi 14 giorni; poi Banca del Giappone ven 22/1, Fed mer 27/1, BCE gio 4/2.
- **Da guardare**: mer 23/12 USD Core PCE Price Index m/m (previsto 0.2%); mer 23/12 USD Final GDP q/q (previsto 4.3%).

## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)

- **crescita**: da leggere (nessuna sorpresa archiviata; curva 10 anni-3 mesi -0,04 pp in 20 giorni)
- **inflazione attesa**: stabile (breakeven 5 anni 2,13% (-0,05 pp in 20 giorni))
- **condizioni finanziarie**: neutre (semaforo neutro: nessun punto oltre le soglie)
- **dollaro**: più forte (dollaro ampio +2,0% in 20 giorni; euro/dollaro -2,6%)

## Tassi e curve

| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Fed funds, limite basso (%) | Fed di New York | 2026-12-17 | 4,00 | +0,00 pp | +0,25 pp |
| Fed funds, limite alto (%) | Fed di New York | 2026-12-17 | 4,25 | +0,00 pp | +0,25 pp |
| BCE, tasso sui depositi (%) | BCE | 2026-12-21 | 2,50 | +0,00 pp | +0,00 pp |
| €STR (%) | BCE | 2026-12-18 | 2,45 | +0,01 pp | +0,00 pp |
| Treasury 2 anni (%) | Tesoro USA | 2026-12-18 | 4,81 | +0,07 pp | +0,18 pp |
| Treasury 10 anni (%) | Tesoro USA | 2026-12-18 | 4,98 | +0,10 pp | +0,06 pp |
| Treasury 30 anni (%) | Tesoro USA | 2026-12-18 | 5,37 | +0,11 pp | +0,06 pp |
| Curva euro AAA 2 anni (%) | BCE | 2026-12-18 | 2,97 | +0,05 pp | -0,06 pp |
| Curva euro AAA 10 anni (%) | BCE | 2026-12-18 | 3,24 | +0,07 pp | -0,12 pp |
| Curva euro AAA 30 anni (%) | BCE | 2026-12-18 | 3,62 | +0,05 pp | -0,04 pp |
| Inclinazione 10-2 anni (pp) | Tesoro USA | 2026-12-18 | 0,17 | +0,03 pp | -0,12 pp |
| Inclinazione euro 10-2 anni (pp) | BCE | 2026-12-18 | 0,27 | +0,02 pp | -0,06 pp |
| Differenziale 10 anni USA meno euro (pp) | Tesoro USA e BCE | 2026-12-18 | 1,75 | +0,03 pp | +0,18 pp |

## Cambi

| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Euro/dollaro | BCE | 2026-12-18 | 1,0704 | -1,07% | -2,60% |
| Euro/franco | BCE | 2026-12-18 | 0,9293 | -0,04% | +0,76% |
| Euro/yen | BCE | 2026-12-18 | 172,87 | -0,89% | -0,85% |
| Dollaro ampio pesato (indice) | stima del desk da cambi BCE e pesi Fed H.10 | 2026-12-18 | 103,97 | +0,66 punti | +1,99 punti |

## Prossime decisioni delle banche centrali

- **Banca del Giappone** ven 22/1, mattina (ora non fissa) (tra 32 giorni): nessun mercato Polymarket liquido
- **Fed** mer 27/1, ore 20:00 (tra 37 giorni): nessun mercato Polymarket liquido
- **BCE** gio 4/2, ore 14:15 (tra 45 giorni): tassi fermi 90%, rialzo 25 pb 9%, taglio 50+ pb 0%, taglio 25 pb 0%
- **Banca d'Inghilterra** gio 4/2, ore 13:00 (tra 45 giorni): nessun mercato Polymarket liquido

## Serie non disponibili oggi
- EURGBP: TimeoutError: The read operation timed out
