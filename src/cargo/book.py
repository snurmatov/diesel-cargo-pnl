"""The book: physical legs, futures hedges, daily position, MTM and P&L explain.

Sign convention: a sale leg is long the price it floats on (revenue rises with
the index), a purchase leg is short it. A futures position is long when lots > 0.
"""
from dataclasses import dataclass, field

import pandas as pd

from .units import GAL_PER_BBL, LOT_BBL


@dataclass
class PhysicalLeg:
    name: str
    side: int                    # +1 sale, -1 purchase
    volume_bbl: float
    index: str                   # "spot" (NYH ULSD assessment) or "F1" (prompt futures settlement)
    pricing_dates: list          # equal volume prices on each date
    premium: float               # $/gal added to the index average
    trade_date: pd.Timestamp

    def per_day(self) -> float:
        return self.volume_bbl / len(self.pricing_dates)

    def unpriced_bbl(self, t) -> float:
        return self.per_day() * sum(d > t for d in self.pricing_dates)

    def value(self, t, m: pd.DataFrame) -> float:
        """Signed dollar value at date t: fixed days at their fixing, open days at today's index."""
        if t < self.trade_date:
            return 0.0
        idx = m[self.index]
        px = [idx[d] if d <= t else idx[t] for d in self.pricing_dates]
        avg = sum(px) / len(px)
        return self.side * self.volume_bbl * GAL_PER_BBL * (avg + self.premium)


@dataclass
class FuturesTrade:
    date: pd.Timestamp
    lots: int                    # negative = sold
    price: float                 # executed at settlement (TAS)


@dataclass
class Book:
    legs: list
    trades: list = field(default_factory=list)

    # ---- positions -------------------------------------------------------
    def lots(self, t) -> int:
        return sum(tr.lots for tr in self.trades if tr.date <= t)

    def flat_exposure_bbl(self, t, hedged: bool = True) -> float:
        """Barrels that gain one gallon-price unit when the prompt future rises by it."""
        phys = sum(l.side * l.unpriced_bbl(t) for l in self.legs if l.trade_date <= t)
        return phys + (self.lots(t) * LOT_BBL if hedged else 0)

    def basis_exposure_bbl(self, t) -> float:
        """Open barrels indexed to the spot assessment rather than the future."""
        return sum(l.side * l.unpriced_bbl(t) for l in self.legs
                   if l.index == "spot" and l.trade_date <= t)

    # ---- valuation -------------------------------------------------------
    def futures_mtm(self, t, m) -> float:
        f = m["F1"][t]
        return sum(tr.lots * LOT_BBL * GAL_PER_BBL * (f - tr.price) for tr in self.trades if tr.date <= t)

    def mtm(self, t, m, hedged: bool = True) -> float:
        phys = sum(l.value(t, m) for l in self.legs)
        return phys + (self.futures_mtm(t, m) if hedged else 0.0)


def hedge_on_pricing(book: Book, m: pd.DataFrame) -> Book:
    """Trade the prompt future at settlement on every pricing day so the
    book stays flat-price neutral to the nearest lot."""
    days = sorted({d for l in book.legs for d in l.pricing_dates})
    for d in days:
        target = -round(book.flat_exposure_bbl(d, hedged=False) / LOT_BBL)
        trade = target - book.lots(d)
        if trade:
            book.trades.append(FuturesTrade(d, int(trade), float(m["F1"][d])))
    return book


def daily_explain(book: Book, m: pd.DataFrame, start) -> pd.DataFrame:
    """Daily MTM and its exact split into new deals, flat price and basis."""
    dates = [d for d in m.index if d >= start]
    rows, prev = [], None
    for t in dates:
        new = sum(l.value(t, m) for l in book.legs if l.trade_date == t)
        if prev is None:
            flat = basis = unhedged_flat = 0.0
        else:
            dF = m["F1"][t] - m["F1"][prev]
            db = m["basis"][t] - m["basis"][prev]
            flat = book.flat_exposure_bbl(prev) * GAL_PER_BBL * dF
            basis = book.basis_exposure_bbl(prev) * GAL_PER_BBL * db
            unhedged_flat = book.flat_exposure_bbl(prev, hedged=False) * GAL_PER_BBL * dF
        rows.append({
            "date": t, "spot": m["spot"][t], "F1": m["F1"][t], "basis": m["basis"][t],
            "purchase_unpriced_bbl": sum(l.unpriced_bbl(t) for l in book.legs if l.side < 0 and l.trade_date <= t),
            "sale_unpriced_bbl": sum(l.unpriced_bbl(t) for l in book.legs if l.side > 0 and l.trade_date <= t),
            "futures_lots": book.lots(t),
            "flat_exposure_bbl": book.flat_exposure_bbl(t),
            "flat_exposure_unhedged_bbl": book.flat_exposure_bbl(t, hedged=False),
            "basis_exposure_bbl": book.basis_exposure_bbl(t),
            "pnl_new_deals": new, "pnl_flat_price": flat, "pnl_basis": basis,
            "pnl_unhedged_flat": unhedged_flat,
            "mtm": book.mtm(t, m), "mtm_unhedged": book.mtm(t, m, hedged=False),
        })
        prev = t
    df = pd.DataFrame(rows).set_index("date")
    df["pnl_total"] = df[["pnl_new_deals", "pnl_flat_price", "pnl_basis"]].sum(axis=1)
    df["unexplained"] = df["mtm"].diff().fillna(df["mtm"]) - df["pnl_total"]
    return df
