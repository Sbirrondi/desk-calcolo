"""B-178. Ampiezza storica di un paniere di azioni come segnale per i backtest (`ampiezza:<PANIERE>`).

Per ogni seduta: quota (in %) dei titoli del paniere che chiudono sopra la propria media a 200 sedute. Un titolo entra nel
conto solo quando ha 200 sedute di storia; sotto `MINIMO_TITOLI` titoli validi il segnale manca. Usa solo chiusure fino
a quella seduta, quindi vale dalla seduta dopo come ogni altro segnale.

Il paniere `EUROZONA` sono le stesse 40 grandi azioni della scheda `2026-12-14-momento-azioni-eurozona.md`: società di
oggi con storia lunga, quindi con bias di sopravvivenza (quelle uscite dall'Euro Stoxx 50 mancano e l'ampiezza passata
risulta un po' più alta del vero).
"""

from __future__ import annotations

import pandas as pd

PANIERI = {
    "EUROZONA": [
        "ASML.AS", "SAP.DE", "MC.PA", "SIE.DE", "TTE.PA", "ALV.DE", "SAN.PA", "OR.PA", "AIR.PA", "SU.PA",
        "DTE.DE", "IBE.MC", "BNP.PA", "ENEL.MI", "ISP.MI", "SAN.MC", "BBVA.MC", "AI.PA", "CS.PA", "MUV2.DE",
        "ITX.MC", "EL.PA", "RMS.PA", "DG.PA", "SAF.PA", "BAS.DE", "BAYN.DE", "BMW.DE", "MBG.DE", "VOW3.DE",
        "ADS.DE", "DB1.DE", "IFX.DE", "ENI.MI", "UCG.MI", "INGA.AS", "AD.AS", "KER.PA", "RI.PA", "BN.PA"],
}
MEDIA = 200
MINIMO_TITOLI = 25


def quota_sopra_media(chiusure: dict[str, pd.Series], media: int = MEDIA, minimo: int = MINIMO_TITOLI) -> pd.Series:
    """Quota % dei titoli sopra la loro media a `media` sedute, sui giorni feriali.

    Ogni titolo si misura sul proprio calendario; una chiusura mancante vale al più 5 giorni feriali (feste locali)."""
    sopra = {}
    for t, s in chiusure.items():
        s = s.dropna().astype(float).sort_index()
        mm = s.rolling(media, min_periods=media).mean()
        sopra[t] = (s > mm).astype(float).where(mm.notna()).dropna()
    if not sopra:
        raise ValueError("ampiezza: nessun titolo")
    tab = pd.concat(sopra, axis=1).sort_index()
    tab = tab[tab.index.day_of_week < 5].ffill(limit=5)
    return (100 * tab.mean(axis=1)).where(tab.notna().sum(axis=1) >= minimo).dropna()


def storico_ampiezza(paniere: str) -> pd.Series:  # pragma: no cover - rete, gira solo in Actions
    from .backtest import storico_yahoo

    if paniere not in PANIERI:
        raise ValueError(f"ampiezza: paniere sconosciuto {paniere}. Disponibili: {', '.join(PANIERI)}")
    chiusure, mancanti = {}, []
    for t in PANIERI[paniere]:
        try:
            chiusure[t] = storico_yahoo(t)
        except Exception as e:  # noqa: BLE001 - un titolo senza storia non ferma il segnale, ma si dichiara
            mancanti.append(f"{t} ({type(e).__name__})")
    if mancanti:
        print(f"ampiezza:{paniere}: titoli senza storia: {', '.join(mancanti)}")
    if len(chiusure) < 0.9 * len(PANIERI[paniere]):
        raise ValueError(f"ampiezza:{paniere}: solo {len(chiusure)} titoli su {len(PANIERI[paniere])}")
    return quota_sopra_media(chiusure)
