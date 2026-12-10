"""The business the synthetic ledger imitates, as rough round numbers.

These are the owner's judgement about how the business runs, deliberately
coarse. They are not measured from the real ledger, which stays private.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from tcg_bank.domain import EntryKind


class Exit(StrEnum):
    """How an Item leaves the business in the simulation, or that it stays."""

    SOLD = "sold"
    TRADED = "traded"
    RIPPED = "ripped"
    LOST = "lost"
    HELD = "held"


def _money(low: str, high: str) -> tuple[Decimal, Decimal]:
    return Decimal(low), Decimal(high)


@dataclass(frozen=True)
class BusinessProfile:
    entries: int = 2000
    start: date = date(2024, 7, 1)
    end: date = date(2026, 11, 30)

    # Shares of purchases.
    buy_mix: dict[EntryKind, float] = field(
        default_factory=lambda: {
            EntryKind.SINGLE: 0.70,
            EntryKind.SLAB: 0.10,
            EntryKind.SEALED: 0.15,
            EntryKind.LOT: 0.03,
            EntryKind.EXPENSE: 0.02,
        }
    )
    cost: dict[EntryKind, tuple[Decimal, Decimal]] = field(
        default_factory=lambda: {
            EntryKind.SINGLE: _money("5", "150"),
            EntryKind.SLAB: _money("30", "600"),
            EntryKind.SEALED: _money("25", "250"),
            EntryKind.LOT: _money("50", "1000"),
            EntryKind.EXPENSE: _money("5", "60"),
        }
    )
    partner_split_share: float = 0.05  # bought 50/50: only half the cost is the business's

    # How an Item leaves. Whatever isn't listed is still held at the end.
    single_and_slab_exits: dict[Exit, float] = field(
        default_factory=lambda: {Exit.SOLD: 0.50, Exit.TRADED: 0.30, Exit.LOST: 0.02}
    )
    sealed_exits: dict[Exit, float] = field(
        default_factory=lambda: {Exit.SOLD: 0.25, Exit.TRADED: 0.25, Exit.RIPPED: 0.25}
    )
    holding_share: float = 0.10  # of held Items
    unverified_sealed_share: float = 0.50  # of held Sealed bought before tracking began
    usual_days_held: tuple[int, int] = (7, 56)
    long_days_held: tuple[int, int] = (57, 180)
    long_hold_share: float = 0.20

    # Sale Proceeds as a multiple of Cost Basis.
    usual_markup: tuple[float, float] = (1.0, 2.0)
    big_markup: tuple[float, float] = (2.0, 4.0)
    big_markup_share: float = 0.10
    loss_markup: tuple[float, float] = (0.5, 1.0)
    loss_share: float = 0.10
    whatnot_label_share: float = 0.05  # most sales are just "Sold"

    # Grading, Trades, Rips and Lots.
    graded_share: float = 0.10  # of Singles
    grading_fee: Decimal = Decimal("25.00")
    grading_days: tuple[int, int] = (60, 120)
    two_for_one_share: float = 0.30  # Trades that bring back two Items
    zeroed_out_share: float = 0.25  # of two-Item Trades
    pulls_per_rip: tuple[int, int] = (3, 8)
    items_per_lot: tuple[int, int] = (3, 10)
    fully_itemized_share: float = 0.60

    # Planted data problems, as shares of the rows each one can affect.
    sold_without_price_share: float = 0.02
    ignored_sell_price_share: float = 0.03
    disposed_without_date_share: float = 0.03
    rounding_share: float = 0.05
    blank_type_per_1000: int = 1
    empty_rows_per_1000: int = 2
