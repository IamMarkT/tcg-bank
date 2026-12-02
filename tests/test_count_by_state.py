"""Seam 3: how many Items are in each state."""

from factories import entry

from tcg_bank.domain import EntryKind, State, count_by_state


def test_lots_and_expenses_are_not_counted():
    entries = [
        entry(status="Inventory"),
        entry(status="Inventory", kind=EntryKind.LOT),
        entry(status="Complete", kind=EntryKind.EXPENSE),
    ]
    counts = count_by_state(entries)
    assert counts[State.INVENTORY] == 1
    assert counts[State.COMPLETE] == 0


def test_counts_items_in_each_state_including_empty_ones():
    entries = [
        entry(status="Inventory"),
        entry(status="Inventory"),
        entry(status="NULL"),
        entry(status="Sold"),
        entry(status="Traded"),
    ]
    assert count_by_state(entries) == {
        State.INVENTORY: 2,
        State.GRADING_PIPELINE: 0,
        State.HOLDING: 0,
        State.UNVERIFIED: 1,
        State.DISPOSED: 2,
        State.COMPLETE: 0,
    }
