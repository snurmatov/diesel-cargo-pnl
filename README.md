# Diesel cargo: daily position, mark-to-market and P&L explain

A hypothetical 30,000-tonne diesel cargo, marked every trading day against real New York Harbor prices from November and December 2026. The project produces what a commercial analyst on an oil desk sends the trader each morning: the position report, the mark-to-market (MTM) of every deal, the daily P&L split by driver, and a list of prices that look wrong before anyone relies on them.

The deal is invented. Every price is real: the New York Harbor ultra-low-sulphur diesel (ULSD) spot assessment published by the US Energy Information Administration, and NYMEX ULSD futures settlements for January, February and March 2027.

## Result

| | Hedged | Unhedged |
|---|---:|---:|
| Margin locked on the trade date | $106,073 | $106,073 |
| Flat price P&L | $4,825 | -$4,667,558 |
| Basis P&L | $300,384 | $300,384 |
| **Total P&L** | **$411,282** | **-$4,261,101** |

Diesel fell by more than $1 a gallon while the cargo was on the books. The cargo was bought at an average of $4.06 a gallon and sold at an average January settlement of $3.42, so without a hedge the trade would have lost $4.3m. Selling January futures as the purchase priced, and buying them back as the sale priced, kept the book within 500 barrels of flat every day and turned the same cargo into a $411k profit. The hedge trades at settlement, the price the sale is fixed on, so the only flat price P&L left comes from rounding to whole lots; what remains is the margin and the basis.

![Cumulative P&L](output/cumulative_pnl.png)

## The deal

| | Purchase | Sale |
|---|---|---|
| Volume | 30,000 t = 223,500 bbl | 223,500 bbl |
| Price | Average NYH spot, 16-20 Nov, plus 1.0 c/gal | Average January ULSD settlement, 1-15 Dec, plus 20.0 c/gal |
| Agreed | 13 Nov 2026 | 13 Nov 2026 |

On the trade date neither leg has priced, so the book carries no flat price risk: the purchase is short the price and the sale is long it. What it does carry is basis risk, because the purchase floats on spot and the sale on futures. Once the purchase starts pricing, the trader owns fixed-price barrels that will be sold at a floating price, so the book turns long. The hedge sells about 45 lots of January futures at settlement on each purchase pricing day and buys back about 20 lots on each of the 11 sale pricing days.

![Daily position](output/position.png)

## How the book is marked

Each leg is valued as fixed days at their fixing and open days at today's index:

```
leg value = side x barrels x 42 x (average of [fixed prices, today's price for open days] + premium)
futures MTM = lots x 1,000 x 42 x (today's settlement - trade price)
```

The daily P&L then splits exactly into three drivers, using positions at the previous close:

```
new deals   = value of deals booked today
flat price  = net flat exposure (bbl) x 42 x change in the January settlement
basis       = open spot-indexed barrels x 42 x change in (spot - January settlement)
```

Pricing a day does not create P&L on its own, because a day that fixes today fixes at the price it was already marked at. The test suite checks that the three drivers add up to the change in MTM on every day, and the Excel report repeats that check in a column of its own; the largest break is under one cent.

## Price checks

Before the book is marked, every series goes through six checks: stale prices, repeated volumes, thin sessions, jumps measured against recent volatility, missing prints and a kinked futures curve. Nothing is corrected automatically. Eleven flags came up in the public data:

- The spot assessment on 11 Nov repeated the 10 Nov value of $4.204 exactly, in a market moving several cents a day, and 12 Oct did the same. A desk would ask the price source to confirm before marking on it.
- On 23 and 24 Nov, after a 20-cent fall in the January contract, the January-February-March butterfly reached -2.4 c/gal, 3 to 4.5 standard deviations from its level earlier in the month.
- On 16 Dec all three contracts reported exactly the same volume as on 15 Dec, which suggests a copied record rather than a new one. The 17 Dec prices were an intraday snapshot on about a ninth of normal volume. Both days are kept out of the marks, which is why the book ends on 15 Dec.
- No spot or futures prices were published on 26 Nov (Thanksgiving).

![Prices](output/prices.png)

## Files

| Path | What it holds |
|---|---|
| `src/cargo/book.py` | Legs, futures trades, positions, MTM, hedge rule and the daily P&L explain |
| `src/cargo/checks.py` | The six price checks |
| `src/cargo/deal.py` | The hypothetical trade |
| `run_report.py` | Marks the book and writes everything in `output/` |
| `output/Daily P&L report.xlsx` | Deal inputs, the daily book with live formulas, futures trades, price checks and the curve |
| `output/daily_book.csv`, `futures_trades.csv`, `price_checks.csv` | The same tables as CSV |
| `tests/test_book.py` | 11 tests: units, exact attribution, hedge within one lot, final MTM equal to cash, signs, known data faults |
| `data/` | The prices and where they came from |

```
pip install -r requirements.txt
python run_report.py
pytest
```

## Limits

- The deal is hypothetical: no freight, storage, financing, demurrage or inspection costs.
- The December 2026 futures contract expired on 30 Nov and its history is not publicly available, so both pricing and hedging use the January contract. On a real desk the November purchase would be hedged in December futures and rolled, which adds a time-spread line to the P&L explain.
- Futures prices are daily closes from Yahoo Finance, which match NYMEX settlements closely but are not the official CME file.
- The spot series is the EIA's daily New York Harbor ULSD price (source: Refinitiv), used here as a stand-in for the Platts or Argus assessment a physical contract would reference.
