"""Seam 2: Realized Profit over a period (see ADR-0001)."""

from datetime import date
from decimal import Decimal

import pytest
from factories import entry

from tcg_bank.domain import EntryKind, realized_profit

YEAR_START = date(2026, 1, 1)
YEAR_END = date(2026, 12, 31)


def test_sold_item_realizes_proceeds_minus_cost_basis():
    sold = entry(cost_basis="95.83", sale_proceeds="170.00")
    assert realized_profit([sold], YEAR_START, YEAR_END) == Decimal("74.17")


@pytest.mark.parametrize("status", ["Traded", "Ripped"])
def test_basis_transfers_realize_nothing_even_with_junk_sell_price(status):
    # The spreadsheet books the traded Cloud card as a $501 loss; the basis
    # actually moved to the Items received.
    transferred = entry(status=status, cost_basis="501.00", sale_proceeds="0")
    assert realized_profit([transferred], YEAR_START, YEAR_END) == Decimal("0")


def test_period_includes_both_end_dates_and_nothing_outside():
    sales = [
        entry(sale_proceeds="1", date_moved=date(2025, 12, 31)),  # day before: out
        entry(sale_proceeds="10", date_moved=date(2026, 1, 1)),  # first day: in
        entry(sale_proceeds="100", date_moved=date(2026, 12, 31)),  # last day: in
        entry(sale_proceeds="1000", date_moved=date(2027, 1, 1)),  # day after: out
    ]
    assert realized_profit(sales, YEAR_START, YEAR_END) == Decimal("110")


def test_only_items_realize_profit():
    # The real ledger has a Table Fees Expense marked "Sold".
    expense = entry(kind=EntryKind.EXPENSE, cost_basis="50", sale_proceeds="80")
    lot = entry(kind=EntryKind.LOT, cost_basis="550.16", sale_proceeds="700")
    assert realized_profit([expense, lot], YEAR_START, YEAR_END) == Decimal("0")


def test_lost_item_realizes_its_full_cost_basis_as_a_loss():
    lost = entry(status="Lost", cost_basis="9.39")
    assert realized_profit([lost], YEAR_START, YEAR_END) == Decimal("-9.39")
