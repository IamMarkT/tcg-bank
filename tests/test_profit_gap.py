"""Phase 2, seam 3: reconciling Notion's stored Profit with Realized Profit.

Notion's total is its stored Profit on rows that should carry profit (Sold and
Lost) moved within the period. Each gap line names one cause of the difference.
"""

from datetime import date
from decimal import Decimal

from factories import row

from tcg_bank.ingest import GapLine, profit_gap

YEAR_START = date(2026, 1, 1)
YEAR_END = date(2026, 12, 31)


def test_rows_that_agree_leave_no_gap_and_trades_are_not_in_notions_total():
    sold = row(ID="3")  # Sell $170.00, Cost $95.83, stored Profit $74.17
    traded = row(ID="9", Status="Traded", **{"Sell Price": "", "Profit": "-$501.00"})

    gap = profit_gap([sold, traded], YEAR_START, YEAR_END)

    assert gap.notion_total == Decimal("74.17")
    assert gap.computed_total == Decimal("74.17")
    assert gap.lines == ()


def test_sold_row_without_price_is_a_gap_line():
    # Notion books it as a full loss; the import leaves it out.
    no_price = row(ID="77", **{"My Cost": "$40.00", "Sell Price": "", "Profit": "-$40.00"})

    gap = profit_gap([no_price], YEAR_START, YEAR_END)

    assert gap.notion_total == Decimal("-40.00")
    assert gap.computed_total == Decimal("0")
    assert gap.lines == (GapLine("sold_without_price", Decimal("40.00"), ("77",)),)


def test_penny_differences_are_rounding():
    # Real row 1598: Notion keeps unrounded values behind the displayed Profit.
    pennies = row(ID="1598", **{"Sell Price": "$59.47", "My Cost": "$32.31", "Profit": "$27.17"})

    gap = profit_gap([pennies], YEAR_START, YEAR_END)

    assert gap.lines == (GapLine("rounding", Decimal("-0.01"), ("1598",)),)


def test_stored_profit_off_by_more_than_a_cent_is_its_own_cause():
    # Sell $170.00 - Cost $95.83 = $74.17, but Notion stored $100.00.
    stale = row(ID="5", Profit="$100.00")

    gap = profit_gap([stale], YEAR_START, YEAR_END)

    assert gap.lines == (GapLine("stored_profit_differs", Decimal("-25.83"), ("5",)),)


def test_profit_on_an_expense_is_not_realized():
    # The real ledger has a Table Fees Expense marked "Sold".
    fees = row(
        ID="1070",
        Type="Table Fees",
        **{"My Cost": "$50.00", "Sell Price": "$80.00", "Profit": "$30.00"},
    )

    gap = profit_gap([fees], YEAR_START, YEAR_END)

    assert gap.lines == (GapLine("not_an_item", Decimal("-30.00"), ("1070",)),)


def test_notion_total_plus_every_line_equals_the_computed_total():
    rows = [
        row(ID="3"),  # agrees: 74.17 both ways
        row(ID="77", **{"My Cost": "$40.00", "Sell Price": "", "Profit": "-$40.00"}),
        row(ID="1598", **{"Sell Price": "$59.47", "My Cost": "$32.31", "Profit": "$27.17"}),
        row(ID="5", Profit="$100.00"),
        row(
            ID="1070", Type="Table Fees", **{"My Cost": "$50", "Sell Price": "$80", "Profit": "$30"}
        ),
        row(ID="40", Status="Lost", **{"My Cost": "$9.39", "Sell Price": "", "Profit": "-$9.39"}),
        row(ID="41", **{"Date Moved": "12/31/2025"}),  # sold last year: in neither total
    ]

    gap = profit_gap(rows, YEAR_START, YEAR_END)

    # Notion: 74.17 - 40.00 + 27.17 + 100.00 + 30.00 - 9.39 = 181.95
    # Ours:   74.17 +  0    + 27.16 +  74.17 +  0    - 9.39 = 166.11
    assert gap.notion_total == Decimal("181.95")
    assert gap.computed_total == Decimal("166.11")
    assert gap.notion_total + sum(line.amount for line in gap.lines) == gap.computed_total
