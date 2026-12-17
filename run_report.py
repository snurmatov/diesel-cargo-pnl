"""Mark the book for every day from trade date to the last fixing and write the outputs."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent / "src"))
from cargo import checks, deal  # noqa: E402
from cargo.book import daily_explain  # noqa: E402
from cargo.data import market  # noqa: E402
from cargo.units import GAL_PER_BBL, LOT_BBL  # noqa: E402

OUT = Path(__file__).parent / "output"
OUT.mkdir(exist_ok=True)

M = market("2026-11-02", "2026-12-15")
BOOK = deal.build(M)
DF = daily_explain(BOOK, M, deal.TRADE_DATE)
FLAGS = checks.run_all()


def save_csv():
    DF.round(4).to_csv(OUT / "daily_book.csv")
    FLAGS.to_csv(OUT / "price_checks.csv", index=False)
    pd.DataFrame([{"date": t.date.date(), "contract": "HOF27", "lots": t.lots, "price": t.price}
                  for t in BOOK.trades]).to_csv(OUT / "futures_trades.csv", index=False)


# ---------------------------------------------------------------- Excel ----
ARIAL = "Arial"
BLUE = Font(name=ARIAL, color="0000FF")
BLACK = Font(name=ARIAL)
BOLD = Font(name=ARIAL, bold=True)
HEAD = Font(name=ARIAL, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
YELLOW = PatternFill("solid", fgColor="FFFF00")
THIN = Border(bottom=Side(style="thin", color="999999"))
USD = '#,##0;(#,##0);"-"'
BBL = '#,##0;(#,##0);"-"'
PX = '0.0000'


def header(ws, row, names, widths=None):
    for j, n in enumerate(names, 1):
        c = ws.cell(row=row, column=j, value=n)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[row].height = 45
    for j, w in enumerate(widths or [], 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def excel():
    wb = Workbook()

    # Deal sheet: inputs
    d = wb.active
    d.title = "Deal"
    d["A1"] = "Hypothetical diesel cargo: deal ticket and inputs"
    d["A1"].font = Font(name=ARIAL, bold=True, size=13)
    rows = [
        ("Trade date", deal.TRADE_DATE.date(), "Deal agreed after the 13 Nov settlement"),
        ("Cargo (tonnes)", deal.CARGO_TONNES, "Ultra-low-sulphur diesel"),
        ("Barrels per tonne", 7.45, "Typical for ULSD"),
        ("Cargo (barrels)", "=B4*B5", "Formula"),
        ("Gallons per barrel", GAL_PER_BBL, ""),
        ("Barrels per futures lot", LOT_BBL, "NYMEX ULSD (HO) = 42,000 gallons"),
        ("Purchase premium ($/gal)", deal.PURCHASE_PREMIUM, "Over the 5-day NYH spot average, 16-20 Nov"),
        ("Sale premium ($/gal)", deal.SALE_PREMIUM, "Over the January ULSD settlement average, 1-15 Dec"),
    ]
    for i, (k, v, note) in enumerate(rows, 3):
        d.cell(row=i, column=1, value=k).font = BLACK
        c = d.cell(row=i, column=2, value=v)
        c.font = BLACK if isinstance(v, str) and v.startswith("=") else BLUE
        if i in (9, 10):
            c.fill, c.number_format = YELLOW, PX
        if i in (4, 6, 8):
            c.number_format = BBL
        d.cell(row=i, column=3, value=note).font = Font(name=ARIAL, italic=True, color="666666")
    d["A13"] = "Legend: blue = input, black = formula, yellow = key assumption. Prices: EIA (spot), NYMEX via Yahoo Finance (futures)."
    d["A13"].font = Font(name=ARIAL, italic=True)
    for col, w in zip("ABC", (30, 16, 55)):
        d.column_dimensions[col].width = w

    # Daily book sheet: prices and positions as values, P&L as formulas
    b = wb.create_sheet("Daily book")
    names = ["Date", "NYH spot ($/gal)", "Jan ULSD F1 ($/gal)", "Basis ($/gal)",
             "Purchase unpriced (bbl)", "Sale unpriced (bbl)", "Futures (lots)",
             "Net flat exposure (bbl)", "Net flat exposure (lots)", "Basis exposure (bbl)",
             "New deals ($)", "Flat price P&L ($)", "Basis P&L ($)", "Total P&L ($)",
             "MTM ($, engine)", "Check: ΔMTM less P&L", "Unhedged flat P&L ($)",
             "Cumulative P&L hedged ($)", "Cumulative P&L unhedged ($)"]
    header(b, 1, names, [12, 11, 11, 10, 13, 13, 10, 13, 11, 13, 13, 13, 13, 13, 13, 12, 14, 15, 15])
    G = "Deal!$B$7"
    for i, (t, r) in enumerate(DF.iterrows(), 2):
        vals = [t.date(), r.spot, r.F1, f"=B{i}-C{i}", r.purchase_unpriced_bbl, r.sale_unpriced_bbl,
                int(r.futures_lots), f"=F{i}-E{i}+G{i}*Deal!$B$8", f"=H{i}/Deal!$B$8", f"=-E{i}",
                round(r.pnl_new_deals, 2)]
        if i == 2:
            vals += [0, 0]
        else:
            vals += [f"=H{i-1}*{G}*(C{i}-C{i-1})", f"=J{i-1}*{G}*(D{i}-D{i-1})"]
        vals += [f"=K{i}+L{i}+M{i}", round(r.mtm, 2)]
        vals += [f"=O{i}-N{i}" if i == 2 else f"=(O{i}-O{i-1})-N{i}"]
        vals += [0 if i == 2 else f"=(F{i-1}-E{i-1})*{G}*(C{i}-C{i-1})"]
        vals += [f"=N{i}" if i == 2 else f"=R{i-1}+N{i}"]
        vals += [f"=K{i}+L{i}+Q{i}" if i == 2 else f"=S{i-1}+K{i}+M{i}+Q{i}"]
        for j, v in enumerate(vals, 1):
            c = b.cell(row=i, column=j, value=v)
            c.font = BLACK if (isinstance(v, str) and v.startswith("=")) else BLUE
            c.number_format = {1: "dd-mmm-yy", 2: PX, 3: PX, 4: PX}.get(j, BBL if j in (5, 6, 7, 8, 10) else USD)
            if j == 9:
                c.number_format = '0.0;(0.0);"-"'
    n = len(DF) + 1
    tot = n + 2
    b.cell(row=tot, column=1, value="Total").font = BOLD
    for col in "KLMNQ":
        c = b[f"{col}{tot}"]
        c.value, c.font, c.number_format = f"=SUM({col}2:{col}{n})", BOLD, USD
    c = b[f"P{tot}"]
    c.value, c.font, c.number_format = f"=MAX(P2:P{n})-MIN(P2:P{n})", BOLD, '0.00'
    b.freeze_panes = "B2"

    # Futures trades
    f = wb.create_sheet("Futures trades")
    header(f, 1, ["Date", "Contract", "Lots", "Price ($/gal)", "Notional ($)"], [12, 10, 8, 13, 15])
    for i, t in enumerate(BOOK.trades, 2):
        for j, v in enumerate([t.date.date(), "HOF27", t.lots, t.price, f"=C{i}*Deal!$B$8*Deal!$B$7*D{i}"], 1):
            c = f.cell(row=i, column=j, value=v)
            c.font = BLACK if j == 5 else BLUE
            c.number_format = {1: "dd-mmm-yy", 3: '0;(0)', 4: PX, 5: USD}.get(j, "General")
    k = len(BOOK.trades) + 3
    f[f"A{k}"], f[f"C{k}"] = "Net position", f"=SUM(C2:C{k-2})"
    f[f"A{k}"].font = f[f"C{k}"].font = BOLD

    # Summary
    s = wb.create_sheet("Summary", 0)
    s["A1"] = "Daily P&L explain: hedged diesel cargo, 13 Nov to 15 Dec 2026"
    s["A1"].font = Font(name=ARIAL, bold=True, size=13)
    lines = [
        ("Margin locked at trade date ($)", f"='Daily book'!K{tot}"),
        ("Flat price P&L, hedged ($)", f"='Daily book'!L{tot}"),
        ("Basis P&L ($)", f"='Daily book'!M{tot}"),
        ("Total P&L, hedged ($)", f"='Daily book'!N{tot}"),
        ("Flat price P&L if unhedged ($)", f"='Daily book'!Q{tot}"),
        ("Total P&L if unhedged ($)", f"='Daily book'!S{n}"),
        ("Loss avoided by the hedge ($)", "=B6-B8"),
        ("Largest open flat exposure, hedged (bbl)", f"=MAX(MAX('Daily book'!H2:H{n}),-MIN('Daily book'!H2:H{n}))"),
        ("Largest attribution break ($)", f"=MAX(MAX('Daily book'!P2:P{n}),-MIN('Daily book'!P2:P{n}))"),
        ("Futures position at end (lots)", f"='Futures trades'!C{k}"),
        ("Price checks raised", len(FLAGS)),
    ]
    for i, (lab, v) in enumerate(lines, 3):
        s.cell(row=i, column=1, value=lab).font = BLACK
        c = s.cell(row=i, column=2, value=v)
        c.font = BLACK if isinstance(v, str) else BLUE
        c.number_format = USD if i < 10 else ('#,##0.00' if i == 11 else '#,##0')
    s["A15"] = ("The book is marked on NYH spot and January ULSD settlements. P&L splits exactly into new deals, "
                "flat price and basis; the check column on the Daily book sheet should be zero on every row.")
    s["A15"].font = Font(name=ARIAL, italic=True)
    s.column_dimensions["A"].width = 42
    s.column_dimensions["B"].width = 16

    # Price checks
    p = wb.create_sheet("Price checks")
    header(p, 1, ["Date", "Series", "Check", "Value", "Detail"], [12, 16, 18, 11, 70])
    for i, r in enumerate(FLAGS.itertuples(index=False), 2):
        for j, v in enumerate([r.date, r.series, r.check, None if pd.isna(r.value) else r.value, r.detail], 1):
            c = p.cell(row=i, column=j, value=v)
            c.font = BLACK
            if j == 1:
                c.number_format = "dd-mmm-yy"

    # Prices and curve
    c = wb.create_sheet("Prices and curve")
    header(c, 1, ["Date", "NYH spot", "Jan 27 (F1)", "Feb 27 (F2)", "Mar 27 (F3)", "Basis", "Jan-Feb spread",
                  "Feb-Mar spread", "Butterfly"], [12, 10, 10, 10, 10, 10, 12, 12, 10])
    for i, (t, r) in enumerate(M.iterrows(), 2):
        vals = [t.date(), r.spot, r.F1, r.F2, r.F3, f"=B{i}-C{i}", f"=C{i}-D{i}", f"=D{i}-E{i}", f"=C{i}-2*D{i}+E{i}"]
        for j, v in enumerate(vals, 1):
            cell = c.cell(row=i, column=j, value=v)
            cell.font = BLACK if j > 5 else BLUE
            cell.number_format = "dd-mmm-yy" if j == 1 else PX
    wb.save(OUT / "Daily P&L report.xlsx")


# ---------------------------------------------------------------- charts ---
def charts():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(M.index, M["spot"], color="#1f3864", lw=2, label="NYH ULSD spot (EIA)")
    ax.plot(M.index, M["F1"], color="#c55a11", lw=2, label="January ULSD futures (NYMEX)")
    for days, lab, col in [(deal.PURCHASE_DAYS, "purchase prices", "#a9d18e"),
                           (deal.sale_days(M), "sale prices", "#f4b183")]:
        ax.axvspan(days[0] - pd.Timedelta(hours=12), days[-1] + pd.Timedelta(hours=12), color=col, alpha=0.35, label=lab)
    ax.axvline(deal.TRADE_DATE, color="grey", ls="--", lw=1)
    ax.text(deal.TRADE_DATE, ax.get_ylim()[1] * 0.995, " trade date", va="top", fontsize=9, color="grey")
    ax.set_ylabel("$ per gallon")
    ax.set_title("Diesel fell more than $1 a gallon while the cargo was on the books")
    ax.legend(loc="lower left", frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.tight_layout()
    fig.savefig(OUT / "prices.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.2))
    hedged = DF["mtm"] / 1e6
    unhedged = DF["mtm_unhedged"] / 1e6
    ax.plot(DF.index, hedged, color="#1f3864", lw=2.2, label="hedged with January futures")
    ax.plot(DF.index, unhedged, color="#c00000", lw=2.2, label="unhedged")
    ax.axhline(0, color="black", lw=0.8)
    ax.annotate(f"${hedged.iloc[-1]:.2f}m", (DF.index[-1], hedged.iloc[-1]), xytext=(6, 4),
                textcoords="offset points", color="#1f3864", fontweight="bold")
    ax.annotate(f"-${-unhedged.iloc[-1]:.2f}m", (DF.index[-1], unhedged.iloc[-1]), xytext=(6, -4),
                textcoords="offset points", color="#c00000", fontweight="bold", va="top")
    ax.set_ylabel("cumulative P&L, $m")
    ax.set_title("Same cargo, same prices: the hedge kept the margin")
    ax.legend(loc="lower left", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(DF.index[0], DF.index[-1] + pd.Timedelta(days=4))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.tight_layout()
    fig.savefig(OUT / "cumulative_pnl.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.bar(DF.index, DF["flat_exposure_unhedged_bbl"] / LOT_BBL, color="#bdd7ee", width=0.8, label="physical exposure (lots)")
    ax.bar(DF.index, DF["futures_lots"], color="#c55a11", width=0.5, label="futures hedge (lots)")
    ax.plot(DF.index, DF["flat_exposure_bbl"] / LOT_BBL, color="black", marker="o", ms=3, lw=1, label="net exposure (lots)")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylabel("lots of 1,000 bbl")
    ax.set_title("Daily position: futures sold as the purchase priced, bought back as the sale priced")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False, ncol=3, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.tight_layout()
    fig.savefig(OUT / "position.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    save_csv()
    excel()
    charts()
    s = DF[["pnl_new_deals", "pnl_flat_price", "pnl_basis", "pnl_total", "pnl_unhedged_flat"]].sum()
    print(s.round(0).to_string())
    print("unhedged total", round(DF["mtm_unhedged"].iloc[-1]))
    print("max unexplained", DF["unexplained"].abs().max())
    print("flags", len(FLAGS))
