# Borse emergenti solo con il dollaro debole
Famiglia: strategia · 16/12/2026 · Claude (fucina, quant) · Stato: da testare (il verdetto lo scrive il backtest)

## In una riga
Tenere le borse emergenti (EEM) solo quando il dollaro ponderato per il commercio (FRED `DTWEXBGS`) è sotto la sua
media di un anno; con il dollaro forte, liquidità. Fuori dall'AI per costruzione: un'idea su valute e cicli globali.

## Cosa si dice online
- **Analisti, ottimisti sugli emergenti:** Franklin Templeton/ClearBridge (7/12/2026,
  [Advisor Perspectives](https://www.advisorperspectives.com/commentaries/2026/12/07/emerging-markets-earnings-lead-prices-follow?topic=etf))
  vede utili in crescita anche nel 2027 e sconto record sull'S&P 500; J.P. Morgan AM scrive che gli emergenti
  [hanno ancora strada](https://am.jpmorgan.com/lu/en/asset-management/per/insights/strategy-report/why-emerging-markets-have-more-room-to-run).
  La stessa ClearBridge ammette che il vento a favore del 2025 (dollaro in calo, tagli dei tassi) si è girato.
- **Mercato e cronaca:** la Fed è attesa ad alzare i tassi e il dollaro (DXY) è vicino al massimo di 21 mesi
  intorno a 105 ([FXStreet, 9/12](https://www.fxstreet.com/news/us-dollar-index-dxy-flatlines-below-10500-ahead-of-the-fed-202612091238);
  [MarketWatch/Morningstar, 6/12](https://morningstar.com/news/marketwatch/202612065/us-dollar-rally-faces-a-major-test-as-the-fed-and-a-key-inflation-report-loom));
  le proiezioni della Fed lasciano aperti rialzi nel 2027 e le valute emergenti cedono
  ([Finimize, 10/12](https://finimize.com/content/feds-2027-rate-path-pressures-emerging-market-currencies)).
- **Folla (forum e newsletter):** il tema «emergenti a sconto, è il momento di comprare» è molto diffuso
  ([Yahoo/Motley Fool](https://finance.yahoo.com/news/eem-every-investor-know-betting-165506104.html)); nelle
  newsletter in `fonti/` del 14 e 16/12 il dollaro non compare.
- **Dove siamo diversi:** gli analisti guardano la valutazione, la regola guarda il prezzo del denaro in dollari.
  Oggi la regola direbbe di **stare fuori** e aspettare che il dollaro giri, contro il coro del «comprare lo sconto».

## L'idea
**Ipotesi economica.** Un dollaro forte stringe le condizioni finanziarie di chi si indebita in dollari, cioè
aziende e Stati emergenti: il credito transfrontaliero e gli investimenti rallentano (Avdjiev, Bruno, Koch e Shin,
«The Dollar Exchange Rate as a Global Risk Factor», IMF Economic Review 2019; Hofmann, Shim e Shin, BIS Working
Paper 538). Il dollaro si muove in cicli lunghi, quindi la tendenza di un anno porta informazione sui mesi dopo.

**Regole esatte** (regola `segnale_soglia` già nel motore, nessun codice nuovo):
- universo: EEM (iShares MSCI Emerging Markets, negoziabile) e `fred:DTWEXBGS@10` (dollaro ampio della Fed, solo
  segnale);
- segnale: dollaro lisciato su `media` sedute, poi z rispetto alla sua storia di 252 sedute; `verso: -1` guarda il
  dollaro sotto la media;
- entrata: tutto su EEM quando −z supera `entrata` (0 = dollaro sotto la media di un anno); uscita: liquidità
  quando −z torna sotto 0;
- ritardo: 10 giorni sulla serie FRED (`@10`). La Fed pubblica il dato H.10 una volta a settimana, il lunedì, per la
  settimana prima: il ritardo automatico dei dati giornalieri (2 giorni) avrebbe usato numeri non ancora usciti;
- taglia per il PM: 1.000 € di EEM quando la regola è accesa, senza leva. Stop scritto del desk: −20% dal prezzo
  d'entrata del trade (perdita massima 200 €). Il motore multi-titolo non simula gli stop, quindi lo stop non entra
  nel verdetto: il drawdown del backtest dice quanto sarebbe scattato;
- costi: 5 punti base per cambio di posizione (EEM è tra gli ETF più scambiati).

Varianti considerate, e nessun'altra: `media` 10 o 50, `entrata` 0 o 0,5 (4 tentativi per lo Sharpe deflazionato).
L'ingresso chiede −z strettamente sopra `entrata`, l'uscita −z strettamente sotto 0: con `entrata` 0,5 c'è una
banda asimmetrica contro i falsi segnali, con `entrata` 0 nessuna banda.

```backtest
universo: [EEM, "fred:DTWEXBGS@10"]
regola: segnale_soglia
parametri: {media: 10, finestra: 252, entrata: 0.0, uscita: 0.0, verso: -1}
prove:
  media: [10, 50]
  entrata: [0.0, 0.5]
direzione: long
costi_bps: 5
dal: 2006-01-01
```

Il confronto del motore è EEM comprato e tenuto. La storia comune parte dal 2006 (primo dato di `DTWEXBGS`), il
segnale dal 2007: il campione include il 2008, il 2013 (taper tantrum), il dollaro forte 2014-15 e 2022.

## Numeri (fonte e data per ognuno)
| Dato | Valore | Fonte |
|---|---:|---|
| UUP (ETF sul dollaro, proxy del segnale) al 15/12/2026 | 30,26 $ | Massive, barre giornaliere, letto il 16/12 |
| Media di UUP sulle ultime 252 sedute | 28,09 $ (+7,7% sopra) | calcolo sulle stesse barre |
| UUP al 31/12/2025 | 27,03 $ (+12% da inizio anno) | Massive |
| EEM al 15/12/2026 | 54,79 $ | Massive |
| EEM, massimo dell'anno | 71,21 $ il 22/6/2026 (oggi −23%) | Massive |
| EEM al 31/12/2025 | 54,71 $ (pari da inizio anno) | Massive |

Lettura di oggi con il proxy UUP: dollaro sopra la media di un anno, regola **spenta** (liquidità). Il dato FRED
vero lo leggerà il backtest su Actions (FRED è bloccato dal container).

## Cosa la smentirebbe
- Verdetto del motore diverso da PROMOSSA: Sharpe fuori campione sotto quello di EEM meno 0,1, oppure drawdown
  non migliore di EEM comprato e tenuto.
- Robustezza: se vince solo una delle 4 varianti, o se il risultato viene tutto dal 2008, l'effetto è fragile.
- Dal vivo: se nei prossimi 12 mesi EEM sale più del 15% mentre il dollaro resta sopra la media, la regola perde
  proprio il rimbalzo che gli analisti si aspettano (rischio dichiarato, non un errore di calcolo).

## Critico e quant (16/12)
- **Critico (regge con modifiche, probabilità di promozione stimata 15-20%).** Il legame EEM-dollaro è in buona
  parte contemporaneo (EEM è quotato in dollari), e una media di un anno entra ed esce in ritardo: la regola perde i
  rimbalzi a V con il dollaro ancora alto (2009, 2016, 2020, fine 2022) e, oggi, il primo rimbalzo dopo il −23%.
  Pochi cicli lunghi del dollaro in 20 anni (2008, 2014-15, 2022) fanno quasi tutto il risultato; le 4 varianti sono
  molto correlate. Il confronto con EEM al 100% è troppo facile per il drawdown di una regola che sta fuori metà del
  tempo, mentre la liquidità a rendimento zero la penalizza. La serie `DTWEXBGS` usa i pesi rivisti di oggi (errore
  piccolo). Fatto: controllo `2026-12-16-emergenti-sopra-media-controllo.md` (filtro sul prezzo di EEM) e proposta
  `backlog/proposte/2026-12-16-confronto-pari-esposizione.md` (pari esposizione e T-bill sulla liquidità).
  **Invalida:** Sharpe fuori campione non superiore al controllo sul prezzo, o vantaggio che sparisce togliendo il
  2008-09.
- **Quant (tutto ok).** Il blocco si legge, il peso su EEM coincide con «dollaro lisciato sotto la media a 252» su
  dati finti, il ritardo `@10` è applicato da `desk/fonti_quant.py`, l'aritmetica della tabella torna (+7,7%,
  +12%, −23%). Nel caso peggiore (passeggiata casuale) 1-1,6 ingressi all'anno: i 5 punti base costano 10-30 punti
  base l'anno. Per 1.000 € in euro pesano di più cambio e commissioni del broker, che il motore non conta.

## Backtest (2026-12-16, `desk backtest`)

**Verdetto: BOCCIATA** · solo 24 trade fuori campione (minimo 30); Sharpe fuori campione 0,18 sotto 0,50; Sharpe deflazionato 0,69 sotto 0,95 (può essere fortuna); Sharpe 0,18 sotto quello del confronto (0,28) meno 0,10.

| | Strategia (fuori campione) | Pesi uguali |
|---|---:|---:|
| Rendimento annuo | 1,5% | 3,8% |
| Volatilità annua | 12,2% | 21,4% |
| Sharpe | 0,18 | 0,28 |
| Max drawdown | -32,9% | -39,8% |
| Trade | 24 | 1 |
| Esposizione | 38,5% | 100,0% |

Periodo fuori campione 2010-03-19 → 2026-12-14 (walk-forward ancorata in 5 blocchi). Sharpe deflazionato 0,69 su 4 tentativi. Costi 5 bps per cambio, tasso privo di rischio zero. Esecuzione alla chiusura del segnale (serve un ordine a fine seduta). Storia 21,7 anni, dati Yahoo Finance (prezzi rettificati) scaricati da GitHub Actions.

Universo EEM, fred:DTWEXBGS@10 (i simboli con ^ sono solo segnali); storia comune dal 2006-01-12. Esposizione lorda media 0,38, rotazione annua 2,71 volte il capitale. Il confronto è il portafoglio a pesi uguali dei simboli negoziabili, senza costi.

### Regime del cockpit fuori campione

| | Rialzo | Neutro | Stress |
|---|---:|---:|---:|
| Sedute | 2181 | 1275 | 911 |
| Media netta per seduta (pb) | 1,04 | 0,68 | 0,76 |
| Sharpe strategia | 0,19 | 0,15 | 0,20 |
| Sharpe confronto | 0,08 | 0,57 | 0,32 |
| Esito sullo Sharpe | debole | debole | debole |

Storico settimanale ricostruito al 2026-12-16, soggetto a revisioni. Per ogni seduta vale il venerdì precedente. Escluse 0 sedute per dati mancanti o non validi. Servono 60 sedute e due Sharpe calcolabili. Esito favorevole con Sharpe ≥ 0,50 e almeno pari al confronto meno 0,10. La diagnosi non cambia la promozione.
