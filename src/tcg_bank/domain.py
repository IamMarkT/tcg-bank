"""Business rules for the ledger. Terms match CONTEXT.md."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


class State(StrEnum):
    INVENTORY = "Inventory"
    GRADING_PIPELINE = "Grading Pipeline"
    HOLDING = "Holding"
    UNVERIFIED = "Unverified"
    DISPOSED = "Disposed"
    COMPLETE = "Complete"


class Disposal(StrEnum):
    """How a Disposed Item left the business."""

    SOLD = "Sold"
    TRADED = "Traded"
    RIPPED = "Ripped"
    LOST = "Lost"


class SalesChannel(StrEnum):
    """Where a sale happened. None on an Item means the channel is unknown."""

    WHATNOT = "Whatnot"


@dataclass(frozen=True)
class LedgerStatus:
    state: State
    disposal: Disposal | None = None
    sales_channel: SalesChannel | None = None


_LEDGER_LABELS: dict[str, LedgerStatus] = {
    "Inventory": LedgerStatus(State.INVENTORY),
    "NULL": LedgerStatus(State.UNVERIFIED),
    "Ready to be Graded": LedgerStatus(State.GRADING_PIPELINE),
    "In-Grading (Fees not included)": LedgerStatus(State.GRADING_PIPELINE),
    "Personal Collection": LedgerStatus(State.HOLDING),
    "Sold": LedgerStatus(State.DISPOSED, Disposal.SOLD),
    "Sold via Whatnot": LedgerStatus(State.DISPOSED, Disposal.SOLD, SalesChannel.WHATNOT),
    "Traded": LedgerStatus(State.DISPOSED, Disposal.TRADED),
    "Ripped": LedgerStatus(State.DISPOSED, Disposal.RIPPED),
    "Lost": LedgerStatus(State.DISPOSED, Disposal.LOST),
    "Complete": LedgerStatus(State.COMPLETE),
}


def status_from_ledger(label: str) -> LedgerStatus:
    """Translate a Status label from the Notion ledger into a domain status."""
    try:
        return _LEDGER_LABELS[label]
    except KeyError:
        known = ", ".join(sorted(_LEDGER_LABELS))
        raise ValueError(f"Unknown ledger status {label!r}. Known labels: {known}") from None


class EntryKind(StrEnum):
    SINGLE = "Single"
    SLAB = "Slab"
    SEALED = "Sealed"
    LOT = "Lot"
    EXPENSE = "Expense"


@dataclass(frozen=True)
class Entry:
    """One row of the ledger: an Item, a Lot or an Expense."""

    id: str
    name: str
    kind: EntryKind
    status: LedgerStatus
    cost_basis: Decimal
    sale_proceeds: Decimal | None
    date_acquired: date | None
    date_moved: date | None

    @property
    def is_item(self) -> bool:
        return self.kind in _ITEM_KINDS


_ITEM_KINDS = frozenset({EntryKind.SINGLE, EntryKind.SLAB, EntryKind.SEALED})


def count_by_state(entries: Iterable[Entry]) -> dict[State, int]:
    """Number of Items in each state; every state is present, even at zero."""
    counts = dict.fromkeys(State, 0)
    for e in entries:
        if e.is_item:
            counts[e.status.state] += 1
    return counts


HELD_STATES = (State.INVENTORY, State.GRADING_PIPELINE, State.HOLDING, State.UNVERIFIED)


def inventory_value(entries: Iterable[Entry]) -> dict[State, Decimal]:
    """Cost Basis still held by the business, for each held state.

    Lots count: their basis is what has not yet been Itemized. Expenses never count.
    """
    values = dict.fromkeys(HELD_STATES, Decimal("0"))
    for e in entries:
        if e.kind != EntryKind.EXPENSE and e.status.state in values:
            values[e.status.state] += e.cost_basis
    return values


def realized_profit(entries: Iterable[Entry], start: date, end: date) -> Decimal:
    """Realized Profit for Items Disposed between start and end, inclusive."""
    in_period = (e for e in entries if e.is_item and e.date_moved and start <= e.date_moved <= end)
    return sum((_realized(e) for e in in_period), Decimal("0"))


def _realized(entry: Entry) -> Decimal:
    match entry.status.disposal:
        case Disposal.SOLD:
            return entry.sale_proceeds - entry.cost_basis
        case Disposal.LOST:
            return -entry.cost_basis
        case _:
            # Trades and Rips are Basis Transfers; nothing else is disposed.
            return Decimal("0")
