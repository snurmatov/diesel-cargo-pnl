import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cargo import checks, deal  # noqa: E402
from cargo.book import Book, FuturesTrade, PhysicalLeg  # noqa: E402
from cargo.data import market  # noqa: E402
from cargo.units import GAL_PER_BBL, LOT_BBL, tonnes_to_bbl  # noqa: E402

M = market("2026-11-02", "2026-12-15")


@pytest.fixture(scope="module")
def run():
    book = deal.build(M)
    return book, __import__("cargo.book", fromlist=["daily_explain"]).daily_explain(book, M, deal.TRADE_DATE)


def test_units():
    assert tonnes_to_bbl(30_000) == pytest.approx(223_500)
    assert LOT_BBL * GAL_PER_BBL == 42_000


def test_market_has_no_gaps_on_pricing_days():
    for d in list(deal.PURCHASE_DAYS) + deal.sale_days(M):
        assert d in M.index
    assert len(deal.sale_days(M)) == 11


def test_attribution_is_exact(run):
    _, df = run
    assert df["unexplained"].abs().max() < 1e-6


def test_hedge_keeps_book_within_one_lot(run):
    _, df = run
    assert df["flat_exposure_bbl"].abs().max() <= LOT_BBL / 2 + 1e-9


def test_hedge_is_closed_at_the_end(run):
    book, df = run
    assert df["futures_lots"].iloc[-1] == 0
    sold = sum(t.lots for t in book.trades if t.lots < 0)
    assert abs(sold * LOT_BBL + 223_500) <= LOT_BBL / 2


def test_book_is_fully_priced_at_the_end(run):
    _, df = run
    assert df["purchase_unpriced_bbl"].iloc[-1] == 0
    assert df["sale_unpriced_bbl"].iloc[-1] == 0


def test_final_mtm_equals_cash_result(run):
    book, df = run
    vol = tonnes_to_bbl(30_000) * GAL_PER_BBL
    buy = (M["spot"][deal.PURCHASE_DAYS].mean() + deal.PURCHASE_PREMIUM) * vol
    sell = (M["F1"][deal.sale_days(M)].mean() + deal.SALE_PREMIUM) * vol
    fut = sum(-t.lots * LOT_BBL * GAL_PER_BBL * t.price for t in book.trades)  # cash from closing out at trade prices
    assert df["mtm"].iloc[-1] == pytest.approx(sell - buy + fut)


def test_new_deal_pnl_is_booked_once_on_trade_date(run):
    _, df = run
    assert (df["pnl_new_deals"] != 0).sum() == 1
    assert df["pnl_new_deals"].iloc[0] == pytest.approx(df["mtm"].iloc[0])


def test_unhedged_flat_matches_textbook_sign():
    """Long barrels lose money when the future falls."""
    d0, d1 = pd.Timestamp("2026-11-13"), pd.Timestamp("2026-11-16")
    leg = PhysicalLeg("sale", +1, 1000, "F1", [pd.Timestamp("2026-12-15")], 0.0, d0)
    b = Book([leg])
    move = b.mtm(d1, M) - b.mtm(d0, M)
    assert move == pytest.approx(1000 * GAL_PER_BBL * (M["F1"][d1] - M["F1"][d0]))
    assert move < 0


def test_futures_mtm_sign():
    d0, d1 = pd.Timestamp("2026-11-16"), pd.Timestamp("2026-11-23")
    b = Book([], [FuturesTrade(d0, -10, M["F1"][d0])])
    assert b.futures_mtm(d1, M) > 0          # short futures gain in a falling market


def test_checks_find_known_issues():
    flags = checks.run_all()
    stale = flags[flags["check"] == "stale price"]
    assert pd.Timestamp("2026-11-11").date() in set(stale["date"])      # 4.204 repeated
    assert {"thin session", "repeated volume"} <= set(flags["check"])   # 17 Dec snapshot, 16 Dec volume
    hol = flags[(flags["check"] == "no print") & (flags["series"] == "all")]
    assert pd.Timestamp("2026-11-26").date() in set(hol["date"])        # Thanksgiving
