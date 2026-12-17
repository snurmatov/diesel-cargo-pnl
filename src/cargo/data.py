"""Load the public price data and line it up by date."""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data"
PROMPT = "HOF27"            # January 2027 contract: the hedge and pricing reference
CURVE = ["HOF27", "HOG27", "HOH27"]


def load_spot(path: Path = DATA / "eia_nyh_ulsd_spot.csv") -> pd.Series:
    df = pd.read_csv(path, parse_dates=["date"])
    return df.set_index("date")["ulsd_nyh_usd_gal"].sort_index()


def load_futures(path: Path = DATA / "nymex_ulsd_futures.csv") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (closes, volumes), one column per contract."""
    df = pd.read_csv(path, parse_dates=["date"])
    close = df.pivot(index="date", columns="contract", values="close_usd_gal")[CURVE]
    vol = df.pivot(index="date", columns="contract", values="volume")[CURVE]
    return close.sort_index(), vol.sort_index()


def market(start: str, end: str) -> pd.DataFrame:
    """Dates on which both the spot assessment and the prompt settlement exist."""
    spot = load_spot()
    close, _ = load_futures()
    m = pd.concat({"spot": spot, "F1": close[PROMPT], "F2": close["HOG27"], "F3": close["HOH27"]}, axis=1)
    m = m.loc[start:end].dropna(subset=["spot", "F1"])
    m["basis"] = m["spot"] - m["F1"]
    return m
