# desk-calcolo: istruzioni per gli agenti

Motore di calcolo pubblico di un desk di ricerca personale: **backtest delle strategie**, **prova di robustezza**
e **banco di prova**, solo su dati di mercato pubblici e gratuiti (Yahoo Finance, FRED, SEC EDGAR, CBOE).

Nessun dato personale: niente posizioni, conti, tesi d'investimento o comunicazioni. Il codice e le schede delle
strategie arrivano da un repo privato con una copia per lista bianca (`strumenti/calcolo_pubblico.py` del repo
privato), che si ferma se trova parole del portafoglio; i verdetti tornano indietro allo stesso modo.

## Cosa gira qui
| Workflow | Quando | Cosa fa |
|---|---|---|
| Backtest delle strategie | push in `idee/strategie/`, a mano | walk-forward, costi, Sharpe deflazionato; verdetto nella scheda |
| Robustezza delle promosse | domenica 07:15 UTC, a mano | parametri vicini, sottoperiodi, costi doppi |
| Banco di prova | sabato 21:37 UTC, a mano | tutte le regole su tutti i mercati |
| Sensori del mattino | dopo le chiusure (lun-sab), 05:43 UTC di riserva | opzioni dei simboli USA, quote Polymarket, rotazione dei settori |
| Test | PR e push di codice | `pytest -q` |

## Regole
- Niente segreti, niente API a pagamento, niente dati personali. Ogni numero ha una fonte pubblica.
- Le schede in `idee/strategie/` sono copie: si modificano nel repo privato. Qui si scrivono solo le sezioni
  «Backtest» e «Robustezza» e i file di `dati/backtest/`.
- Questo materiale è ricerca, non un consiglio d'investimento.

## Per Claude e Codex
- Non scrivere qui nulla di personale (posizioni, conti, email, nomi): il repo è pubblico.
- Il codice si cambia nel repo privato `ai-desk` e si ricopia con `strumenti/calcolo_pubblico.py esporta`.
