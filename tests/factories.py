"""Builders for test data, so each test states only what it cares about."""

from datetime import date
from decimal import Decimal

from tcg_bank.domain import Entry, EntryKind, status_from_ledger

# A CSV export in Notion's own format: a Sold Single, an Inventory Slab, and a
# Sold row with no Sell Price (which becomes an issue).
EXPORT = """\
Name / Set,Date Acquired,Date Moved,ID,My Cost,Notes,Profit,Sell Price,Status,Type
Jolteon ex - Prismatic Evolution,09/11/2025,01/10/2026,3,$95.83,Show buy,$74.17,$170.00,Sold,Singles
"Victini - 171/086 - SV: Black Bolt (BLK)",08/12/2025,,23,"$1,302.48",,-$302.48,,Inventory,Slabs
Umbreon V - Evolving Skies,07/02/2025,02/14/2026,41,$60.00,,-$60.00,,Sold,Singles
"""


def write_export(directory, text=EXPORT, name="the_bank.csv"):
    """Write text where Notion would put it, including Notion's byte-order mark."""
    path = directory / name
    path.write_text(text, encoding="utf-8-sig")
    return path


def row(**overrides):
    """A ledger row as the CSV export spells it: a valid Sold Single by default."""
    columns = {
        "ID": "3",
        "Name / Set": "Jolteon ex - Prismatic Evolution",
        "Type": "Singles",
        "Status": "Sold",
        "My Cost": "$95.83",
        "Sell Price": "$170.00",
        "Date Acquired": "09/11/2025",
        "Date Moved": "01/10/2026",
        "Profit": "$74.17",
        "Notes": "Bought at a show",
    }
    columns.update(overrides)
    return columns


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
