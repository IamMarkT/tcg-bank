"""Seam 4: Cost Basis the business still holds, broken down by state."""

from decimal import Decimal

from factories import entry

from tcg_bank.domain import EntryKind, State, inventory_value


def test_held_value_is_broken_down_by_state():
    # Your example: a $200 card out at PSA and a $50 card in your Personal
    # Collection mean $0 of Inventory value.
    entries = [
        entry(status="In-Grading (Fees not included)", cost_basis="200"),
        entry(status="Personal Collection", cost_basis="50"),
    ]
    assert inventory_value(entries) == {
        State.INVENTORY: Decimal("0"),
        State.GRADING_PIPELINE: Decimal("200"),
        State.HOLDING: Decimal("50"),
        State.UNVERIFIED: Decimal("0"),
    }


def test_disposed_items_hold_no_value():
    entries = [
        entry(status="Inventory", cost_basis="30"),
        entry(status="Sold", cost_basis="95.83"),
        entry(status="Traded", cost_basis="501.00"),
    ]
    assert inventory_value(entries)[State.INVENTORY] == Decimal("30")


def test_lot_basis_counts_but_expenses_do_not():
    entries = [
        entry(status="Inventory", cost_basis="30"),
        entry(status="Inventory", kind=EntryKind.LOT, cost_basis="256.15"),
        entry(status="Inventory", kind=EntryKind.EXPENSE, cost_basis="40"),
    ]
    assert inventory_value(entries)[State.INVENTORY] == Decimal("286.15")
