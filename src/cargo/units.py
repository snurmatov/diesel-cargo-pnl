"""Unit conventions used across the book."""

GAL_PER_BBL = 42            # US gallons per barrel
BBL_PER_TONNE = 7.45        # typical conversion for ultra-low-sulphur diesel
LOT_BBL = 1_000             # NYMEX ULSD (HO) contract size: 42,000 gallons


def tonnes_to_bbl(tonnes: float) -> float:
    return tonnes * BBL_PER_TONNE


def usd(volume_bbl: float, price_usd_gal: float) -> float:
    """Dollar value of a barrel volume at a price quoted in dollars per gallon."""
    return volume_bbl * GAL_PER_BBL * price_usd_gal
