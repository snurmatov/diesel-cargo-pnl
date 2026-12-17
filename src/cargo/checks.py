"""Curve and price integrity checks run before the book is marked.

Each check returns rows of (date, series, check, value, detail). Nothing is
corrected automatically: a flagged price is shown to the analyst, who decides.
"""
import numpy as np
import pandas as pd

from .data import CURVE, load_futures, load_spot


def _row(date, series, check, value, detail):
    return {"date": pd.Timestamp(date).date(), "series": series, "check": check,
            "value": value, "detail": detail}


def stale_prices(s: pd.Series, name: str) -> list[dict]:
    """A print identical to the previous one is often a copied, not a new, assessment."""
    rows = []
    same = s.eq(s.shift(1))
    for d in s.index[same]:
        prev = s.index[s.index.get_loc(d) - 1]
        rows.append(_row(d, name, "stale price", s[d], f"unchanged from {prev.date()}"))
    return rows


def repeated_volume(v: pd.Series, name: str) -> list[dict]:
    rows = []
    for d in v.index[v.eq(v.shift(1)) & v.notna()]:
        rows.append(_row(d, name, "repeated volume", v[d],
                         "same volume as the previous session: record may be carried forward"))
    return rows


def thin_session(v: pd.Series, name: str, share: float = 0.25) -> list[dict]:
    """Volume far below normal suggests an intraday snapshot, not a settlement."""
    med = v.rolling(10, min_periods=5).median().shift(1)
    rows = []
    for d in v.index[(v < share * med)]:
        rows.append(_row(d, name, "thin session", v[d],
                         f"volume {v[d]:,.0f} against a 10-day median of {med[d]:,.0f}"))
    return rows


def jumps(s: pd.Series, name: str, k: float = 4.0, window: int = 60) -> list[dict]:
    """Daily move larger than k robust standard deviations of recent moves."""
    d = s.diff()
    mad = d.abs().rolling(window, min_periods=15).median().shift(1) * 1.4826
    z = d / mad
    rows = []
    for dt in z.index[z.abs() > k]:
        rows.append(_row(dt, name, "price jump", round(d[dt], 4),
                         f"move of {d[dt]:+.3f} $/gal is {abs(z[dt]):.1f} robust sd"))
    return rows


def missing_prints(spot: pd.Series, fut: pd.DataFrame, start, end) -> list[dict]:
    rows = []
    for d in pd.bdate_range(start, end):
        has_s, has_f = d in spot.index, d in fut.index
        if has_s and has_f:
            continue
        if not has_s and not has_f:
            rows.append(_row(d, "all", "no print", np.nan, "no spot or futures price: market holiday"))
        elif not has_s:
            rows.append(_row(d, "spot", "no print", np.nan, "futures settled but no spot assessment"))
        else:
            rows.append(_row(d, "futures", "no print", np.nan, "spot assessed but no futures settlement"))
    return rows


def curve_shape(fut: pd.DataFrame, k: float = 3.0) -> list[dict]:
    """Flag a kinked curve: the Jan-Feb-Mar butterfly far from its recent level."""
    fly = fut[CURVE[0]] - 2 * fut[CURVE[1]] + fut[CURVE[2]]
    z = (fly - fly.expanding(10).mean().shift(1)) / fly.expanding(10).std().shift(1)
    rows = []
    for d in z.index[z.abs() > k]:
        rows.append(_row(d, "curve", "butterfly outlier", round(fly[d], 4),
                         f"Jan-Feb-Mar butterfly {fly[d]:+.4f} is {abs(z[d]):.1f} sd from its mean"))
    return rows


def run_all(start="2026-11-02", end="2026-12-17") -> pd.DataFrame:
    spot = load_spot()
    close, vol = load_futures()
    rows = []
    rows += stale_prices(spot.loc["2026-06-01":end], "NYH ULSD spot")
    rows += jumps(spot.loc["2026-06-01":end], "NYH ULSD spot")
    rows += missing_prints(spot, close, start, "2026-12-15")
    for c in CURVE:
        rows += stale_prices(close[c], c)
        rows += repeated_volume(vol[c], c)
        rows += thin_session(vol[c], c)
        rows += jumps(close[c], c, window=20)
    rows += curve_shape(close)
    out = pd.DataFrame(rows).sort_values(["date", "series"]).reset_index(drop=True)
    return out
