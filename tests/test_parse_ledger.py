"""Phase 2, seam 1: turning ledger rows into Entries and data-quality issues."""

from datetime import date
from decimal import Decimal

import pytest

from tcg_bank.domain import Entry, EntryKind, status_from_ledger
from tcg_bank.ingest import parse_ledger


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


def test_valid_row_becomes_an_entry():
    result = parse_ledger([row()])
    assert result.entries == [
        Entry(
            id="3",
            name="Jolteon ex - Prismatic Evolution",
            kind=EntryKind.SINGLE,
            status=status_from_ledger("Sold"),
            cost_basis=Decimal("95.83"),
            sale_proceeds=Decimal("170.00"),
            date_acquired=date(2025, 9, 11),
            date_moved=date(2026, 1, 10),
        )
    ]
    assert result.issues == []


def test_bad_row_becomes_an_issue_and_the_rest_still_import():
    good = row(ID="3")
    no_type = row(ID="1201", **{"Name / Set": "Phantasmal Flames Booster Box Case"}, Type="")
    result = parse_ledger([good, no_type])

    assert [e.id for e in result.entries] == ["3"]
    [issue] = result.issues
    assert issue.row_id == "1201"
    assert issue.rule == "invalid_cell"
    assert "Type" in issue.message


def test_unknown_status_becomes_an_issue():
    [issue] = parse_ledger([row(Status="Invetory")]).issues
    assert issue.rule == "invalid_cell"
    assert "Status" in issue.message


@pytest.mark.parametrize("status", ["Sold", "Sold via Whatnot"])
def test_sold_row_without_sell_price_is_dropped_and_reported(status):
    result = parse_ledger([row(ID="77", Status=status, **{"Sell Price": ""})])
    assert result.entries == []
    assert [(i.row_id, i.rule) for i in result.issues] == [("77", "sold_without_price")]


@pytest.mark.parametrize("status", ["Sold", "Traded", "Ripped", "Lost"])
def test_disposed_row_without_date_moved_is_kept_and_reported(status):
    sell_price = "$170.00" if status == "Sold" else ""
    result = parse_ledger(
        [row(ID="88", Status=status, **{"Date Moved": "", "Sell Price": sell_price})]
    )
    assert [e.id for e in result.entries] == ["88"]
    assert [(i.row_id, i.rule) for i in result.issues] == [("88", "disposed_without_date")]


def test_sell_price_on_unsold_row_is_dropped_and_reported():
    result = parse_ledger([row(ID="99", Status="Traded", **{"Sell Price": "$40.00"})])
    [parsed] = result.entries
    assert parsed.sale_proceeds is None
    assert [(i.row_id, i.rule) for i in result.issues] == [("99", "ignored_sell_price")]


def test_zero_sell_price_on_unsold_row_is_dropped_quietly():
    result = parse_ledger([row(Status="Traded", **{"Sell Price": "$0.00"})])
    [parsed] = result.entries
    assert parsed.sale_proceeds is None
    assert result.issues == []


def test_empty_row_is_skipped_silently():
    # Exactly what Notion exported for a row nobody typed into (ID 848).
    blank = {column: "" for column in row()} | {
        "ID": "848",
        "Status": "NULL",
        "Formula": "$0.00",
        "Profit": "$0.00",
        "Sorter": "No",
        "Last edited time": "March 4, 2026 9:00 PM",
    }
    result = parse_ledger([blank])
    assert result.entries == []
    assert result.issues == []


def test_blank_cells_become_none():
    unsold = row(Status="Inventory", **{"Sell Price": "", "Date Moved": "", "Profit": ""})
    [parsed] = parse_ledger([unsold]).entries
    assert parsed.sale_proceeds is None
    assert parsed.date_moved is None


@pytest.mark.parametrize(
    ("ledger_type", "kind"),
    [
        ("Singles", EntryKind.SINGLE),
        ("Slabs", EntryKind.SLAB),
        ("Sealed", EntryKind.SEALED),
        ("Lot", EntryKind.LOT),
        ("Supplies", EntryKind.EXPENSE),
        ("Subscription", EntryKind.EXPENSE),
        ("Table Fees", EntryKind.EXPENSE),
    ],
)
def test_ledger_type_maps_to_entry_kind(ledger_type, kind):
    [parsed] = parse_ledger([row(Type=ledger_type)]).entries
    assert parsed.kind == kind
