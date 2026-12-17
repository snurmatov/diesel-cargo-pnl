# Data

| File | Series | Source | Period |
|---|---|---|---|
| `eia_nyh_ulsd_spot.csv` | New York Harbor ultra-low-sulphur No. 2 diesel spot price, $/gal (series EER_EPD2DXL0_PF4_Y35NY_DPG) | US Energy Information Administration, daily spot prices (source: Refinitiv), read 17 Dec 2026 | 1 Jun to 15 Dec 2026 |
| `nymex_ulsd_futures.csv` | NYMEX NY Harbor ULSD futures (HO), January, February and March 2027 contracts: daily close in $/gal and volume | Yahoo Finance historical data pages (HOF27.NYM, HOG27.NYM, HOH27.NYM), read 17 Dec 2026 | 2 Nov to 17 Dec 2026 |

Notes:

- The 17 Dec futures rows were read at 08:39 EST while the market was open, so they are an intraday snapshot, not a settlement. The price checks flag them and the book does not use them.
- The 16 Dec futures rows repeat the 15 Dec volumes exactly; the checks flag them and the book ends on 15 Dec.
- The December 2026 contract (HOZ26) expired on 30 Nov and is no longer listed, so it is not included.
- EIA stopped publishing NYMEX futures prices after 5 April 2024, which is why the futures come from a different source.
