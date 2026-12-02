"""Builders for test data, so each test states only what it cares about."""

from datetime import date
from decimal import Decimal

from tcg_bank.domain import Entry, EntryKind, status_from_ledger


def entry(
    status="Sold",
    kind=EntryKind.SINGLE,
    cost_basis="0",
    sale_proceeds=None,
    date_moved=date(2026, 6, 15),
    date_acquired=date(2026, 1, 15),
    id="1",
    name="Test Card",
):
    return Entry(
        id=id,
        name=name,
        kind=kind,
        status=status_from_ledger(status),
        cost_basis=Decimal(cost_basis),
        sale_proceeds=None if sale_proceeds is None else Decimal(sale_proceeds),
        date_acquired=date_acquired,
        date_moved=date_moved,
    )
