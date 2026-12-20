# Volatilità corta solo in contango, sul prodotto di oggi (SVXY a −0,5×)
Famiglia: strategia · 20/12/2026 · Claude (team quant, 14° giro) · Stato: scartata (sul prodotto di oggi, dal 2018: Sharpe 0,18 contro 0,34 di SVXY tenuto, 25 trade)

## In una riga
Riprova della «volatilità corta con il filtro VIX» (13/12, da rivedere: Sharpe 0,40, drawdown −56%) solo sulla storia del
prodotto che il PM potrebbe comprare oggi: SVXY a mezza leva corta, in vigore dal 28/2/2018, con la liquidità remunerata.

## Perché la riprovo, e cosa cambia
- Il verdetto del 13/12 mescolava due prodotti: fino al 27/2/2018 SVXY era −1× sul future VIX e il 5/2/2018 ha perso
  oltre l'80% in una seduta. Dal 28/2/2018 ProShares l'ha portato a −0,5×. Il drawdown di allora non si può più ripetere
  con lo stesso strumento (con la mezza leva lo stesso shock costerebbe circa −45%, comunque grande).
- Una sola modifica di sostanza (la data d'inizio, motivata dal cambio del prodotto, non dal risultato) più la liquidità
  remunerata al T-bill (`liquidita: fred:DTB3`), che è contabilità corretta: la regola sta fuori circa un quarto del tempo.
- Ipotesi economica invariata: il premio per il rischio di volatilità si incassa quando la curva dei future è in
  contango (VIX sotto VIX a 3 mesi) e va evitato in backwardation (Simon e Campasano 2014; Johnson 2017).

## Regole
- Lungo SVXY quando VIX/VIX3M chiude sotto `soglia`; fuori quando supera 1 (curva invertita). Pesi decisi alla chiusura,
  tenuti dal giorno dopo. Varianti: `soglia` 0,90 e 0,95 (le stesse del 13/12: nessun tentativo nuovo sui parametri).
- Taglia per il PM: 1.000 € con stop scritto a −25% dal prezzo d'ingresso (perdita massima 250 €, sotto i 500 € per idea).
  Il motore non simula lo stop: il drawdown del backtest dice quanto sarebbe scattato.

```backtest
universo: [SVXY, ^VIX, ^VIX3M]
regola: struttura_vix
parametri: {uscita: 1.0}
prove:
  soglia: [0.90, 0.95]
direzione: long
costi_bps: 15
liquidita: fred:DTB3
dal: 2018-03-01
```

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA (soglia di il PM: Sharpe ≥ SVXY tenuto −0,1 e drawdown migliore).
- Se il vantaggio viene tutto dal marzo 2020 (uscita prima del crollo), l'effetto è un solo episodio.
- Con 8,8 anni di storia e 5 blocchi, il primo blocco è solo in campione: pochi trade attesi, possibile «dati insufficienti».

## Backtest (2026-12-20, `desk backtest`)

**Verdetto: BOCCIATA** · solo 25 trade fuori campione (minimo 30); Sharpe fuori campione 0,18 sotto 0,50; Sharpe deflazionato 0,65 sotto 0,95 (può essere fortuna); Sharpe 0,18 sotto quello del confronto (0,34) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 3,5% | 8,6% |
| Volatilità annua | 30,5% | 38,5% |
| Sharpe | 0,18 | 0,34 |
| Max drawdown | -43,9% | -62,2% |
| Trade | 25 | 1 |
| Esposizione | 85,9% | 100,0% |

Periodo fuori campione 2019-12-03 → 2026-12-18 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,65 su 2 tentativi. Costi 15 bps per cambio. Liquidità remunerata al tasso dei T-bill USA a 3 mesi (fred:DTB3). Sharpe e Sharpe deflazionato sull'eccesso rispetto a DTB3. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 8,8 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (85,9% investito, resto in liquidità a tasso fred:DTB3). Rendimento annuo 8,8%, Sharpe 0,34, max drawdown -56,2%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Universo SVXY, ^VIX, ^VIX3M (i simboli con ^ sono solo segnali); storia comune dal 2018-03-01. Esposizione lorda media 0,86, rotazione annua 6,82 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 878 | 552 | 344 |
| Media netta per seduta (pb) | 4,08 | -2,33 | 10,05 |
| Sharpe strategia | 0,24 | -0,26 | 0,88 |
| Sharpe confronto | 0,40 | 0,25 | 0,36 |
| Esito sullo Sharpe | debole | debole | favorevole |

**Sharpe favorevole solo in stress.**

Storico settimanale ricostruito al 2026-12-18, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
