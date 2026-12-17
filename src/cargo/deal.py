"""The hypothetical trade booked against real 2026 prices."""
import pandas as pd

from .book import Book, PhysicalLeg, hedge_on_pricing
from .units import tonnes_to_bbl

TRADE_DATE = pd.Timestamp("2026-11-13")
CARGO_TONNES = 30_000
PURCHASE_PREMIUM = 0.010    # $/gal over the average NYH spot assessment
SALE_PREMIUM = 0.200        # $/gal over the average January ULSD settlement

PURCHASE_DAYS = pd.to_datetime(["2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20"])


def sale_days(m: pd.DataFrame) -> list:
    return [d for d in m.index if pd.Timestamp("2026-12-01") <= d <= pd.Timestamp("2026-12-15")]


def build(m: pd.DataFrame, hedge: bool = True) -> Book:
    vol = tonnes_to_bbl(CARGO_TONNES)
    legs = [
        PhysicalLeg("Purchase: NYH barge, 5-day spot average", -1, vol, "spot",
                    list(PURCHASE_DAYS), PURCHASE_PREMIUM, TRADE_DATE),
        PhysicalLeg("Sale: delivered, 1-15 Dec January ULSD average", +1, vol, "F1",
                    sale_days(m), SALE_PREMIUM, TRADE_DATE),
    ]
    book = Book(legs)
    return hedge_on_pricing(book, m) if hedge else book
