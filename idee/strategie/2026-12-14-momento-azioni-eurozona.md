# Momento sulle grandi azioni dell'Eurozona (Euro Stoxx 50)
Famiglia: strategia · 14/12/2026 · Claude (team quant) · Stato: da rivedere (SOLIDA alla robustezza del 21/12; promossa dal motore senza margine: Sharpe 0,75 contro 0,83 dei pesi uguali, rendimento uguale, drawdown -36,6% contro -40,1%)

## In una riga
Ogni mese, lunghi sulle 5 o 10 grandi azioni dell'Eurozona salite di più negli ultimi 6 o 12 mesi (escluso l'ultimo
mese). Il passo dopo i settori europei (promossi): dai settori ai singoli titoli.

## Cosa si dice online
Rouwenhorst (JF 1998) trova il momento in 12 paesi europei; Fama e French (2012) e Asness, Moskowitz e Pedersen (2013)
lo confermano sull'Europa, più forte che negli USA. Crash noti: 2009 e i rimbalzi violenti dopo i ribassi.
**Bias di sopravvivenza dichiarato:** l'universo sono 40 grandi aziende di oggi con storia lunga su Yahoo; quelle uscite
dall'indice mancano. Conta la differenza dai pesi uguali degli stessi titoli.

## L'idea
Regola `momento_relativo` come nei settori, ribilancio mensile, costi 15 pb (azioni grandi, spread stretti, più le
imposte sulle transazioni francese e italiana, non modellate).

```backtest
universo: [ASML.AS, SAP.DE, MC.PA, SIE.DE, TTE.PA, ALV.DE, SAN.PA, OR.PA, AIR.PA, SU.PA, DTE.DE, IBE.MC, BNP.PA, ENEL.MI, ISP.MI, SAN.MC, BBVA.MC, AI.PA, CS.PA, MUV2.DE, ITX.MC, EL.PA, RMS.PA, DG.PA, SAF.PA, BAS.DE, BAYN.DE, BMW.DE, MBG.DE, VOW3.DE, ADS.DE, DB1.DE, IFX.DE, ENI.MI, UCG.MI, INGA.AS, AD.AS, KER.PA, RI.PA, BN.PA]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21}
prove:
  finestra: [126, 252]
  primi: [5, 10]
direzione: long
costi_bps: 15
```

## Cosa la smentirebbe
Sharpe non vicino ai pesi uguali degli stessi 40 titoli o drawdown non migliore.


## Robustezza (2026-12-21, `desk robustezza`)

**Esito: SOLIDA** · parametri vicini, sottoperiodi e costi doppi reggono.

- Parametri della scelta finale: `{"salto": 21, "ribilancio": 21, "finestra": 252, "primi": 5}`, Sharpe su tutta la storia 0,78.
- Parametri vicini (±25% gli interi, ±10% i decimali, 8 prove): Sharpe da 0,69 a 0,78.
- Sottoperiodi (strategia / confronto): 2009-2015 0,84 / 0,84; 2015-2021 0,86 / 0,55; 2021-2026 0,64 / 0,88.
- Costi doppi: Sharpe fuori campione 0,68 (con i costi normali 0,75).
- Costo di pareggio: il rendimento composto fuori campione si azzera a 151,18 pb per unità scambiata (la scheda ne usa 15 pb, margine 10,1 volte); parametri scelti fissi, tasso zero, costi nella valuta del titolo (il cambio EUR non è incluso).
- Sharpe deflazionato contando i 307 tentativi di tutto il desk: 0,99 (informativo: il verdetto usa i tentativi del file).

## Ripasso del 23/12/2026 (filtro aggiuntivo e correzione per il caso)

**NON DISTINGUIBILE DAL CASO.** L'esito sopra resta valido com'era: questo ripasso si aggiunge, non lo sostituisce.
- **Dopo tasse e costi, con 1.000 €:** 0,5% l'anno dal 2012-06-15, con circa 51,1 ordini l'anno a 2,19 €. SPY tenuto fa 13,5%, SPY a pari rischio 16,6%. Filtro aggiuntivo: non passato.
- **Contro il caso:** il rapporto d'informazione contro SPY a pari rischio è -0,18. Per distinguerlo dal caso su circa 300 varianti servirebbe almeno 0,76.
- Calcolo: `calcoli/2026-12-23-ripasso-promosse/`, nota `analisi/claude/2026-12-23-ripasso-promosse.md`.

## Backtest (2026-12-23, `desk backtest`)

**Verdetto: PROMOSSA** · supera tutte le soglie.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 14,4% | 14,7% |
| Volatilità annua | 20,9% | 18,4% |
| Sharpe | 0,75 | 0,84 |
| Max drawdown | -36,8% | -40,1% |
| Trade | 371 | 1 |
| Esposizione | 100,0% | 100,0% |

Periodo fuori campione 2012-06-12 → 2026-12-23 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 1,00 su 4 tentativi. Costi 15 bps per cambio. Tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 18,5 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Pesi uguali a pari esposizione (100,0% investito, resto in liquidità a tasso zero). Rendimento annuo 14,7%, Sharpe 0,84, max drawdown -40,1%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

Pesi medi fissi della strategia (100,0% investito, senza costo di finanziamento). Rendimento annuo 17,0%, Sharpe 0,89, max drawdown -41,8%. Il drawdown della strategia è migliore. Il confronto è diagnostico e non cambia il verdetto.

**Avviso: non batte l'indice tenuto alla stessa esposizione media: pesi uguali a pari esposizione (Sharpe 0,84 contro 0,75); pesi medi fissi della strategia (Sharpe 0,89 contro 0,75).** Per la promozione conta anche questo confronto (CEO, 22/12); il verdetto non cambia da solo.

**Contributo al nucleo: non aggiunge** · dopo le tasse +0,3 punti contro il nucleo, drawdown -21,6% contro -19,5% (nucleo) e -14,8% (nucleo con più Treasury).

| 2012-06-15 → 2026-12-22, in euro, dopo le tasse | Nucleo 70/30 | Nucleo + 20% Treasury | Nucleo + 20% strategia |
|---|---:|---:|---:|
| Rendimento annuo dopo le tasse | 9,7% | 8,0% | 10,0% |
| Drawdown (settimanale) | -19,5% | -14,8% | -21,6% |
| Mese peggiore | -8,7% | -7,6% | -10,5% |

Regola del CEO (22/12) in `config/contributo_nucleo.yaml`: per le schede prima del 22/12 è solo informativa. Strategia in euro.

Universo ASML.AS, SAP.DE, MC.PA, SIE.DE, TTE.PA, ALV.DE, SAN.PA, OR.PA, AIR.PA, SU.PA, DTE.DE, IBE.MC, BNP.PA, ENEL.MI, ISP.MI, SAN.MC, BBVA.MC, AI.PA, CS.PA, MUV2.DE, ITX.MC, EL.PA, RMS.PA, DG.PA, SAF.PA, BAS.DE, BAYN.DE, BMW.DE, MBG.DE, VOW3.DE, ADS.DE, DB1.DE, IFX.DE, ENI.MI, UCG.MI, INGA.AS, AD.AS, KER.PA, RI.PA, BN.PA (i simboli con ^ sono solo segnali); storia comune dal 2008-10-24. Esposizione lorda media 1,00, rotazione annua 9,84 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi. Costi sullo scarto tra pesi effettivi e obiettivo a ogni barra, anche a segnale invariato.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 1767 | 1166 | 790 |
| Media netta per seduta (pb) | 5,28 | 6,58 | 7,78 |
| Sharpe strategia | 0,72 | 0,81 | 0,75 |
| Sharpe confronto | 0,83 | 0,67 | 1,13 |
| Esito sullo Sharpe | debole | favorevole | debole |

**Sharpe favorevole solo in neutro.**

Storico settimanale ricostruito al 2026-12-23, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
