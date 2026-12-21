# Apertura macro del 2026-12-21

Da copiare in testa al brief così com'è. Numeri dal codice: FRED (sensori macro del 2026-12-21), BCE Data Portal, Polymarket (sensori alternativi), calendario ufficiale delle banche centrali (`config/banche_centrali.yaml`) e calendario dei dati (Forex Factory).

- **Mappa**: crescita da leggere; inflazione attesa stabile; condizioni finanziarie neutre; dollaro più forte.
- **Tassi**: Fed 4,00-4,25%, BCE depositi 2,50%, Treasury 2a 4,81% (+0,18 pp in 20 g), Treasury 10a 4,98% (+0,06 pp in 20 g), euro AAA 2a 2,97% (-0,16 pp in 20 g), euro AAA 10a 3,21% (-0,23 pp in 20 g), differenziale 10a USA-euro 1,77 pp.
- **Curva 10-2**: USA +0,17 pp (positiva, ferma, -0,12 pp in 20 g); area euro +0,24 pp (positiva, ferma, -0,07 pp in 20 g).
- **Cambi**: euro/dollaro 1,0704 (-2,60% in 20 g), euro/franco 0,93 (+0,76% in 20 g), euro/yen 172,87 (-0,85% in 20 g).

## Mappa (regole del codice; le probabilità le aggiunge l'agente macro)

- **crescita**: da leggere (nessuna sorpresa archiviata; curva 10 anni-3 mesi -0,04 pp in 20 giorni)
- **inflazione attesa**: stabile (breakeven 5 anni 2,13% (-0,05 pp in 20 giorni))
- **condizioni finanziarie**: neutre (semaforo neutro: nessun punto oltre le soglie)
- **dollaro**: più forte (euro/dollaro -2,6% in 20 giorni (dollaro ampio non disponibile))

## Tassi e curve

| Serie | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Fed funds, limite basso (%) | Fed di New York | 2026-12-17 | 4,00 | +0,00 pp | +0,25 pp |
| Fed funds, limite alto (%) | Fed di New York | 2026-12-17 | 4,25 | +0,00 pp | +0,25 pp |
| BCE, tasso sui depositi (%) | BCE | 2026-12-21 | 2,50 | +0,00 pp | +0,00 pp |
| €STR (%) | BCE | 2026-12-17 | 2,44 | +0,00 pp | +0,00 pp |
| Treasury 2 anni (%) | Tesoro USA | 2026-12-18 | 4,81 | +0,07 pp | +0,18 pp |
| Treasury 10 anni (%) | Tesoro USA | 2026-12-18 | 4,98 | +0,10 pp | +0,06 pp |
| Treasury 30 anni (%) | Tesoro USA | 2026-12-18 | 5,37 | +0,11 pp | +0,06 pp |
| Curva euro AAA 2 anni (%) | BCE | 2026-12-17 | 2,97 | -0,01 pp | -0,16 pp |
| Curva euro AAA 10 anni (%) | BCE | 2026-12-17 | 3,21 | +0,01 pp | -0,23 pp |
| Inclinazione 10-2 anni (pp) | Tesoro USA | 2026-12-18 | 0,17 | +0,03 pp | -0,12 pp |
| Inclinazione euro 10-2 anni (pp) | BCE | 2026-12-17 | 0,24 | +0,02 pp | -0,07 pp |
| Differenziale 10 anni USA meno euro (pp) | Tesoro USA e BCE | 2026-12-17 | 1,77 | +0,09 pp | +0,29 pp |

## Cambi

| Cambio | Fonte | Data | Valore | 5 giorni | 20 giorni |
|---|---|---|---:|---:|---:|
| Euro/dollaro | BCE | 2026-12-18 | 1,0704 | -1,07% | -2,60% |
| Euro/franco | BCE | 2026-12-18 | 0,9293 | -0,04% | +0,76% |
| Euro/yen | BCE | 2026-12-18 | 172,87 | -0,89% | -0,85% |
| Euro/sterlina | BCE | 2026-12-18 | 0,8365 | +0,17% | -0,10% |

## Prossime decisioni delle banche centrali

- Calendario vuoto: aggiornare `config/banche_centrali.yaml`.

## Serie non disponibili oggi
- EUR_30A: TimeoutError: The read operation timed out
