"""A simulated card business, written out as a Notion-shaped ledger export.

Each purchase is followed through its life: grading, sale, Trade, Rip or
loss. Trades, Rips and Itemized Lots hand their Cost Basis on to the Items
they produce, so every dollar of basis can be accounted for (Basis Transfer
in CONTEXT.md). The ledger itself records no links between those rows, just
like the real one.
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from tcg_bank.domain import EntryKind
from tcg_bank.synthetic import names
from tcg_bank.synthetic.profile import BusinessProfile, Exit

CENT = Decimal("0.01")
COLUMNS = (
    "Name / Set",
    "Date Acquired",
    "Date Moved",
    "ID",
    "My Cost",
    "Notes",
    "Profit",
    "Sell Price",
    "Status",
    "Type",
)
_TYPE_LABELS = {
    EntryKind.SINGLE: "Singles",
    EntryKind.SLAB: "Slabs",
    EntryKind.SEALED: "Sealed",
    EntryKind.LOT: "Lot",
}


class Plant(StrEnum):
    """A data problem deliberately planted on a row, as the real ledger has them."""

    SOLD_WITHOUT_PRICE = "sold_without_price"
    ROUNDING = "rounding"
    DISPOSED_WITHOUT_DATE = "disposed_without_date"
    IGNORED_SELL_PRICE = "ignored_sell_price"
    BLANK_TYPE = "blank_type"


@dataclass
class _Entry:
    """One ledger row as the simulation knows it, before it is written out."""

    seq: int  # creation order, to break ties between same-day rows
    name: str
    type: str
    cost: Decimal
    acquired: date
    status: str = "Inventory"
    sell: Decimal | None = None
    moved: date | None = None
    # Planted data problems (see _plant).
    plant: Plant | None = None
    stray_sell: Decimal | None = None  # a Sell Price typed onto an unsold row
    profit_error: Decimal = Decimal("0")  # Notion's stored Profit off by a cent


@dataclass
class _Simulation:
    rng: random.Random
    profile: BusinessProfile
    entries: list[_Entry] = field(default_factory=list)
    cash_invested: Decimal = Decimal("0")

    # --- random helpers -------------------------------------------------

    def chance(self, share: float) -> bool:
        return self.rng.random() < share

    def pick(self, weights: dict) -> object:
        keys = list(weights)
        return self.rng.choices(keys, weights=[weights[k] for k in keys])[0]

    def days(self, bounds: tuple[int, int]) -> timedelta:
        return timedelta(days=self.rng.randint(*bounds))

    def money(self, bounds: tuple[Decimal, Decimal]) -> Decimal:
        """Skewed toward the low end, as most cards are cheap and a few are not."""
        low, high = (float(b) for b in bounds)
        return Decimal(low * (high / low) ** self.rng.random()).quantize(CENT, ROUND_HALF_UP)

    def allocate(self, total: Decimal, parts: int) -> list[Decimal]:
        """Allocate total over parts in random proportions; the shares sum to total exactly."""
        weights = [self.rng.random() + 0.1 for _ in range(parts)]
        shares = [(total * Decimal(w / sum(weights))).quantize(CENT) for w in weights[:-1]]
        return [*shares, total - sum(shares, Decimal("0"))]

    # --- the business -----------------------------------------------------

    def add(self, name: str, type_: str, cost: Decimal, acquired: date) -> _Entry:
        entry = _Entry(len(self.entries), name, type_, cost, acquired)
        self.entries.append(entry)
        return entry

    def buy(self, day: date) -> None:
        kind = self.pick(self.profile.buy_mix)
        cost = self.money(self.profile.cost[kind])
        if kind != EntryKind.EXPENSE and self.chance(self.profile.partner_split_share):
            cost = (cost / 2).quantize(CENT)
        self.cash_invested += cost
        match kind:
            case EntryKind.EXPENSE:
                type_ = self.rng.choice(sorted(names.EXPENSES))
                entry = self.add(self.rng.choice(names.EXPENSES[type_]), type_, cost, day)
                entry.status = "Complete"
            case EntryKind.LOT:
                self.lot(cost, day)
            case EntryKind.SEALED:
                self.sealed(cost, day, self.rng.choice(names.SETS))
            case _:
                self.card(kind, cost, day)

    def card_name(self, card_set: names.CardSet | None = None) -> str:
        card_set = card_set or self.rng.choice(names.SETS)
        card = self.rng.choice(card_set.cards)
        return names.card_name(card_set, card, hand_typed=self.chance(0.15))

    def card(self, kind: EntryKind, cost: Decimal, day: date, name: str | None = None) -> None:
        entry = self.add(name or self.card_name(), _TYPE_LABELS[kind], cost, day)
        ready = day
        if kind == EntryKind.SINGLE and self.chance(self.profile.graded_share):
            submitted = day + self.days((3, 30))
            returned = submitted + self.days(self.profile.grading_days)
            if submitted > self.profile.end:
                entry.status = "Ready to be Graded"
                return
            if returned > self.profile.end:
                entry.status = "In-Grading (Fees not included)"
                return
            entry.type = _TYPE_LABELS[EntryKind.SLAB]
            entry.cost += self.profile.grading_fee
            self.cash_invested += self.profile.grading_fee
            ready = returned
        self.leave(entry, ready, self.profile.single_and_slab_exits)

    def sealed(self, cost: Decimal, day: date, card_set: names.CardSet) -> None:
        product = self.rng.choice(names.SEALED_PRODUCTS)
        name = names.sealed_name(card_set, product, hand_typed=self.chance(0.15))
        entry = self.add(name, _TYPE_LABELS[EntryKind.SEALED], cost, day)
        self.leave(entry, day, self.profile.sealed_exits, card_set)

    def lot(self, cost: Decimal, day: date) -> None:
        entry = self.add(self.rng.choice(names.LOT_NAMES), "Lot", cost, day)
        count = self.rng.randint(*self.profile.items_per_lot)
        dates = sorted(day + self.days((1, 60)) for _ in range(count))
        dates = [d for d in dates if d <= self.profile.end]
        if not dates:
            return
        full = len(dates) == count and self.chance(self.profile.fully_itemized_share)
        itemized = cost if full else (cost * Decimal(self.rng.uniform(0.4, 0.8))).quantize(CENT)
        for when, share in zip(dates, self.allocate(itemized, len(dates)), strict=True):
            self.card(EntryKind.SINGLE, share, when)
        entry.cost = cost - itemized
        entry.status = "Complete" if full else "Inventory"

    def leave(
        self,
        entry: _Entry,
        ready: date,
        exits: dict[Exit, float],
        card_set: names.CardSet | None = None,
    ) -> None:
        """Decide how and when an Item leaves the business, if it does."""
        held = 1 - sum(exits.values())
        outcome = self.pick({**exits, Exit.HELD: held})
        if outcome == Exit.HELD:
            entry.status = self.held_status(entry)
            return
        hold = self.profile.long_days_held if self.chance(self.profile.long_hold_share) else None
        moved = ready + self.days(hold or self.profile.usual_days_held)
        if moved > self.profile.end:
            return  # still in Inventory when the export was taken
        entry.moved = moved
        match outcome:
            case Exit.SOLD:
                entry.sell = self.sale_price(entry)
                whatnot = self.chance(self.profile.whatnot_label_share)
                entry.status = "Sold via Whatnot" if whatnot else "Sold"
            case Exit.LOST:
                entry.status = "Lost"
            case Exit.TRADED:
                entry.status = "Traded"
                self.trade(entry.cost, moved)
            case Exit.RIPPED:
                entry.status = "Ripped"
                pulls = self.rng.randint(*self.profile.pulls_per_rip)
                for share in self.allocate(entry.cost, pulls):
                    self.card(EntryKind.SINGLE, share, moved, self.card_name(card_set))

    def held_status(self, entry: _Entry) -> str:
        early = entry.acquired < DATE_MOVED_RECORDED_FROM  # recorded before tracking began
        if entry.type == "Sealed" and early and self.chance(self.profile.unverified_sealed_share):
            return "NULL"
        if self.chance(self.profile.holding_share):
            return "Personal Collection"
        return "Inventory"

    def sale_price(self, entry: _Entry) -> Decimal:
        if entry.cost == 0:  # a Zeroed Out Item still sells for something
            return self.money(self.profile.cost[EntryKind.SINGLE])
        p = self.profile
        if self.chance(p.loss_share):
            markup = p.loss_markup
        elif self.chance(p.big_markup_share):
            markup = p.big_markup
        else:
            markup = p.usual_markup
        return (entry.cost * Decimal(self.rng.uniform(*markup))).quantize(CENT, ROUND_HALF_UP)

    def trade(self, basis: Decimal, day: date) -> None:
        """Received Items share the given-up basis (Trade Allocation), possibly one at $0."""
        two = self.chance(self.profile.two_for_one_share)
        if two and self.chance(self.profile.zeroed_out_share):
            shares = [basis, Decimal("0.00")]
        else:
            shares = self.allocate(basis, 2 if two else 1)
        for share in shares:
            kind = EntryKind.SLAB if self.chance(0.2) else EntryKind.SINGLE
            self.card(kind, share, day)

    def run(self) -> None:
        span = (self.profile.end - self.profile.start).days
        while len(self.entries) < self.profile.entries:
            self.buy(self.profile.start + timedelta(days=self.rng.randint(0, span)))


def _money_text(amount: Decimal) -> str:
    text = f"${abs(amount):,.2f}"
    return f"-{text}" if amount < 0 else text


def _date_text(day: date | None) -> str:
    return "" if day is None else day.strftime("%m/%d/%Y")


# Date Moved has been recorded since 2026; earlier disposals are Pre-Tracking History.
# The same date as ingest.TRACKING_STARTED, written out again so the answer key
# stays an independent check on the importer.
DATE_MOVED_RECORDED_FROM = date(2026, 1, 1)
_DISPOSED = {"Sold", "Sold via Whatnot", "Traded", "Ripped", "Lost"}


def _sold_in_tracking(entry: _Entry) -> bool:
    return entry.status.startswith("Sold") and entry.moved >= DATE_MOVED_RECORDED_FROM


def _plant(sim: _Simulation, entries: list[_Entry]) -> None:
    """Mark rows to carry the data problems the real ledger is known to have."""
    p = sim.profile

    def mark(rule, eligible, share: float | None = None, count: int | None = None):
        pool = [r for r in entries if r.plant is None and eligible(r)]
        k = count if count is not None else round(share * len(pool))
        chosen = sim.rng.sample(pool, min(k, len(pool)))
        for r in chosen:
            r.plant = rule
        return chosen

    mark(Plant.SOLD_WITHOUT_PRICE, _sold_in_tracking, p.sold_without_price_share)
    for r in mark(Plant.ROUNDING, _sold_in_tracking, p.rounding_share):
        r.profit_error = sim.rng.choice([CENT, -CENT])
    mark(
        Plant.DISPOSED_WITHOUT_DATE,
        lambda r: (
            r.status in _DISPOSED
            and r.moved >= DATE_MOVED_RECORDED_FROM
            and r.acquired >= DATE_MOVED_RECORDED_FROM
        ),
        p.disposed_without_date_share,
    )
    for r in mark(
        Plant.IGNORED_SELL_PRICE, lambda r: r.status == "Traded", p.ignored_sell_price_share
    ):
        r.stray_sell = sim.money(p.cost[EntryKind.SINGLE])
    mark(Plant.BLANK_TYPE, lambda r: True, count=max(1, p.entries * p.blank_type_per_1000 // 1000))


def _written_date_moved(entry: _Entry) -> date | None:
    if entry.moved is None or entry.moved < DATE_MOVED_RECORDED_FROM:
        return None
    return None if entry.plant == Plant.DISPOSED_WITHOUT_DATE else entry.moved


def _written_sell_price(entry: _Entry) -> Decimal | None:
    if entry.plant == Plant.SOLD_WITHOUT_PRICE:
        return None
    return entry.sell if entry.sell is not None else entry.stray_sell


def _expected_issues(entry: _Entry) -> list[str]:
    """The Issues the importer should report for this row.

    Rule names are written as text, not taken from ingest.Rule, so the answer
    key stays an independent check on the importer.
    """
    if entry.plant == Plant.BLANK_TYPE:
        return ["invalid_cell"]
    if entry.plant == Plant.SOLD_WITHOUT_PRICE:
        return ["sold_without_price"]
    issues = []
    if entry.status in _DISPOSED and _written_date_moved(entry) is None:
        before = entry.acquired < DATE_MOVED_RECORDED_FROM
        issues.append("pre_tracking_history" if before else "disposed_without_date")
    if entry.plant == Plant.IGNORED_SELL_PRICE:
        issues.append("ignored_sell_price")
    return issues


def _row(entry: _Entry, row_id: str) -> dict[str, str]:
    sell = _written_sell_price(entry)
    return {
        "Name / Set": entry.name,
        "Date Acquired": _date_text(entry.acquired),
        "Date Moved": _date_text(_written_date_moved(entry)),
        "ID": row_id,
        "My Cost": _money_text(entry.cost),
        "Notes": "",
        # Notion's formula: Sell Price (blank counts as 0) minus My Cost.
        "Profit": _money_text((sell or 0) - entry.cost + entry.profit_error),
        "Sell Price": "" if sell is None else _money_text(sell),
        "Status": entry.status,
        "Type": "" if entry.plant == Plant.BLANK_TYPE else entry.type,
    }


def _empty_row(row_id: str) -> dict[str, str]:
    """What Notion exports for a row nobody typed into."""
    return dict.fromkeys(COLUMNS, "") | {"ID": row_id, "Status": "NULL", "Profit": "$0.00"}


# Held labels and the state each one means, written out here rather than taken
# from domain.py, so the answer key is an independent check on it.
_HELD = {
    "Inventory": "Inventory",
    "Ready to be Graded": "Grading Pipeline",
    "In-Grading (Fees not included)": "Grading Pipeline",
    "Personal Collection": "Holding",
    "NULL": "Unverified",
}


def _totals(
    entries: list[_Entry], profile: BusinessProfile
) -> tuple[dict[int, Decimal], dict[str, Decimal]]:
    """Realized Profit per year and Inventory Value per state, as the ledger records them.

    Rows the importer cannot use (a blank Type, Sold with no price) count for
    nothing, and undated disposals fall in no year.
    """
    years = range(profile.start.year, profile.end.year + 1)
    profit = dict.fromkeys(years, Decimal("0.00"))
    inventory = dict.fromkeys(dict.fromkeys(_HELD.values()), Decimal("0.00"))
    for r in entries:
        if r.plant in (Plant.BLANK_TYPE, Plant.SOLD_WITHOUT_PRICE):
            continue
        moved = _written_date_moved(r)
        if moved is not None and r.status.startswith("Sold"):
            profit[moved.year] += r.sell - r.cost
        elif moved is not None and r.status == "Lost":
            profit[moved.year] -= r.cost
        if r.status in _HELD and r.type not in names.EXPENSES:
            inventory[_HELD[r.status]] += r.cost
    return profit, inventory


@dataclass(frozen=True)
class AnswerKey:
    """What the simulation knows to be true about the ledger it wrote."""

    cash_invested: Decimal  # purchases plus grading fees
    issues: tuple[tuple[str, str], ...]  # (row ID, rule) the importer should report
    empty_rows: tuple[str, ...]
    rounding: tuple[str, ...]  # rows whose stored Profit is a cent off
    unverified: tuple[str, ...]  # Sealed Items not yet confirmed to be owned
    realized_profit: dict[int, Decimal]  # per year
    inventory_value: dict[str, Decimal]  # per held state


@dataclass(frozen=True)
class GeneratedLedger:
    rows: list[dict[str, str]]
    answers: AnswerKey


def generate_ledger(seed: int, profile: BusinessProfile | None = None) -> GeneratedLedger:
    """A synthetic ledger export: the same seed always gives the same ledger."""
    sim = _Simulation(random.Random(seed), profile or BusinessProfile())
    sim.run()
    ordered: list[_Entry | None] = sorted(sim.entries, key=lambda r: (r.acquired, r.seq))
    _plant(sim, [r for r in ordered if r is not None])

    p = sim.profile
    empties = max(1, p.entries * p.empty_rows_per_1000 // 1000)
    for slot in sorted(sim.rng.sample(range(len(ordered) + 1), empties), reverse=True):
        ordered.insert(slot, None)

    rows, issues, empty_rows, rounding, unverified = [], [], [], [], []
    for number, entry in enumerate(ordered, start=1):
        row_id = str(number)
        if entry is None:
            rows.append(_empty_row(row_id))
            empty_rows.append(row_id)
            continue
        rows.append(_row(entry, row_id))
        issues.extend((row_id, rule) for rule in _expected_issues(entry))
        if entry.plant == Plant.ROUNDING:
            rounding.append(row_id)
        if entry.status == "NULL":
            unverified.append(row_id)

    profit, inventory = _totals(sim.entries, p)
    answers = AnswerKey(
        cash_invested=sim.cash_invested,
        realized_profit=profit,
        inventory_value=inventory,
        issues=tuple(issues),
        empty_rows=tuple(empty_rows),
        rounding=tuple(rounding),
        unverified=tuple(unverified),
    )
    return GeneratedLedger(rows, answers)
