# Rotazione dei fattori USA: momento tra momentum, qualità, bassa volatilità, valore e taglia
Famiglia: strategia · 23/12/2026 · Claude (team quant) · Stato: in prova

## In una riga
Ogni mese si tengono i fattori azionari USA (uno o due) che hanno reso di più negli ultimi 6 o 12 mesi, saltando l'ultimo
mese. Si cerca se, affiancata al nucleo 70/30, aggiunge rendimento dopo tasse e costi.

## Perché
- Momento dei fattori: Ehsani e Linnainmaa 2022, «Factor Momentum and the Momentum Factor» (Journal of Finance): i fattori
  che hanno reso nell'ultimo anno tendono a continuare.
- Famiglia mai provata dal desk: le prove sui settori e sui paesi ruotano per industria o per mercato, non per stile.
- Limite noto: sono tutte azioni USA, molto correlate col nucleo; può aggiungere rendimento, non difesa.

## Regole, scritte prima della prova (23/12/2026)
- Universo: MTUM, QUAL, USMV, VLUE, SIZE (iShares MSCI USA, dal 2013).
- Ogni 21 sedute: rendimento da t−finestra a t−21; tutto, a pesi uguali, sui `primi` migliori.
- Varianti dichiarate (4): finestra 126 o 252; primi 1 o 2.
- Costi 40 punti base per unità scambiata: la commissione minima di un ordine a scaglioni su Xetra pesa così su una
  quota di poche centinaia di euro.
- Strumento UE: gli ETF iShares MSCI USA Momentum, Quality, Minimum Volatility, Value e Size Factor UCITS (Xetra, EUR).
- Promossa solo se passa la regola del motore (Sharpe ≥ confronto −0,10 e drawdown migliore) **e** la regola del nucleo
  (config/contributo_nucleo.yaml: col 20% del conto aggiunge ≥ 0,30 punti l'anno dopo le tasse con drawdown non peggiore di
  1 punto, oppure toglie ≥ 1 punto di drawdown rispetto al nucleo con il 20% di Treasury in più).

```backtest
universo: [MTUM, QUAL, USMV, VLUE, SIZE]
regola: momento_relativo
parametri: {salto: 21, ribilancio: 21}
prove:
  finestra: [126, 252]
  primi: [1, 2]
direzione: long
costi_bps: 40
dal: 2013-08-01
```

Il confronto del motore sono i cinque fattori a pesi uguali.

## Cosa la smentirebbe
- Verdetto diverso da PROMOSSA, o nessun contributo al nucleo dopo le tasse.
