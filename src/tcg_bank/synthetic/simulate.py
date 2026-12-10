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

from tcg_bank.domain import EntryKind
from tcg_bank.synthetic import names
from tcg_bank.synthetic.profile import BusinessProfile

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


@dataclass
class _Record:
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
    plant: str | None = None
    stray_sell: Decimal | None = None  # a Sell Price typed onto an unsold row
    profit_error: Decimal = Decimal("0")  # Notion's stored Profit off by a cent


@dataclass
class _Simulation:
    rng: random.Random
    profile: BusinessProfile
    records: list[_Record] = field(default_factory=list)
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

    def split(self, total: Decimal, parts: int) -> list[Decimal]:
        """Allocate total over parts in random proportions; the shares sum to total exactly."""
        weights = [self.rng.random() + 0.1 for _ in range(parts)]
        shares = [(total * Decimal(w / sum(weights))).quantize(CENT) for w in weights[:-1]]
        return [*shares, total - sum(shares, Decimal("0"))]

    # --- the business -----------------------------------------------------

    def record(self, name: str, type_: str, cost: Decimal, acquired: date) -> _Record:
        rec = _Record(len(self.records), name, type_, cost, acquired)
        self.records.append(rec)
        return rec

    def buy(self, day: date) -> None:
        kind = self.pick(self.profile.buy_mix)
        cost = self.money(self.profile.cost[kind])
        if kind != EntryKind.EXPENSE and self.chance(self.profile.partner_split_share):
            cost = (cost / 2).quantize(CENT)
        self.cash_invested += cost
        match kind:
            case EntryKind.EXPENSE:
                type_ = self.rng.choice(sorted(names.EXPENSES))
                rec = self.record(self.rng.choice(names.EXPENSES[type_]), type_, cost, day)
                rec.status = "Complete"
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
        rec = self.record(name or self.card_name(), _TYPE_LABELS[kind], cost, day)
        ready = day
        if kind == EntryKind.SINGLE and self.chance(self.profile.graded_share):
            submitted = day + self.days((3, 30))
            returned = submitted + self.days(self.profile.grading_days)
            if submitted > self.profile.end:
                rec.status = "Ready to be Graded"
                return
            if returned > self.profile.end:
                rec.status = "In-Grading (Fees not included)"
                return
            rec.type = _TYPE_LABELS[EntryKind.SLAB]
            rec.cost += self.profile.grading_fee
            self.cash_invested += self.profile.grading_fee
            ready = returned
        self.leave(rec, ready, self.profile.card_exits)

    def sealed(self, cost: Decimal, day: date, card_set: names.CardSet) -> None:
        product = self.rng.choice(names.SEALED_PRODUCTS)
        name = names.sealed_name(card_set, product, hand_typed=self.chance(0.15))
        rec = self.record(name, _TYPE_LABELS[EntryKind.SEALED], cost, day)
        self.leave(rec, day, self.profile.sealed_exits, card_set)

    def lot(self, cost: Decimal, day: date) -> None:
        rec = self.record(self.rng.choice(names.LOT_NAMES), "Lot", cost, day)
        count = self.rng.randint(*self.profile.items_per_lot)
        dates = sorted(day + self.days((1, 60)) for _ in range(count))
        dates = [d for d in dates if d <= self.profile.end]
        if not dates:
            return
        full = len(dates) == count and self.chance(self.profile.fully_itemized_share)
        itemized = cost if full else (cost * Decimal(self.rng.uniform(0.4, 0.8))).quantize(CENT)
        for when, share in zip(dates, self.split(itemized, len(dates)), strict=True):
            self.card(EntryKind.SINGLE, share, when)
        rec.cost = cost - itemized
        rec.status = "Complete" if full else "Inventory"

    def leave(
        self,
        rec: _Record,
        ready: date,
        exits: dict[str, float],
        card_set: names.CardSet | None = None,
    ) -> None:
        """Decide how and when an Item leaves the business, if it does."""
        held = 1 - sum(exits.values())
        outcome = self.pick({**exits, "held": held})
        if outcome == "held":
            rec.status = self.held_status(rec)
            return
        hold = self.profile.long_days_held if self.chance(self.profile.long_hold_share) else None
        moved = ready + self.days(hold or self.profile.usual_days_held)
        if moved > self.profile.end:
            return  # still in Inventory when the export was taken
        rec.moved = moved
        match outcome:
            case "sold":
                rec.sell = self.sale_price(rec)
                whatnot = self.chance(self.profile.whatnot_label_share)
                rec.status = "Sold via Whatnot" if whatnot else "Sold"
            case "lost":
                rec.status = "Lost"
            case "traded":
                rec.status = "Traded"
                self.trade(rec.cost, moved)
            case "ripped":
                rec.status = "Ripped"
                pulls = self.rng.randint(*self.profile.pulls_per_rip)
                for share in self.split(rec.cost, pulls):
                    self.card(EntryKind.SINGLE, share, moved, self.card_name(card_set))

    def held_status(self, rec: _Record) -> str:
        early = rec.acquired < date(2025, 1, 1)
        if rec.type == "Sealed" and early and self.chance(self.profile.unverified_sealed_share):
            return "NULL"
        if self.chance(self.profile.personal_collection_share):
            return "Personal Collection"
        return "Inventory"

    def sale_price(self, rec: _Record) -> Decimal:
        if rec.cost == 0:  # a Zeroed Out Item still sells for something
            return self.money(self.profile.cost[EntryKind.SINGLE])
        p = self.profile
        if self.chance(p.loss_share):
            markup = p.loss_markup
        elif self.chance(p.big_markup_share):
            markup = p.big_markup
        else:
            markup = p.usual_markup
        return (rec.cost * Decimal(self.rng.uniform(*markup))).quantize(CENT, ROUND_HALF_UP)

    def trade(self, basis: Decimal, day: date) -> None:
        """Received Items share the given-up basis (Trade Allocation), possibly one at $0."""
        two = self.chance(self.profile.two_for_one_share)
        if two and self.chance(self.profile.zeroed_out_share):
            shares = [basis, Decimal("0.00")]
        else:
            shares = self.split(basis, 2 if two else 1)
        for share in shares:
            kind = EntryKind.SLAB if self.chance(0.2) else EntryKind.SINGLE
            self.card(kind, share, day)

    def run(self) -> None:
        span = (self.profile.end - self.profile.start).days
        while len(self.records) < self.profile.entries:
            self.buy(self.profile.start + timedelta(days=self.rng.randint(0, span)))


def _money_text(amount: Decimal) -> str:
    text = f"${abs(amount):,.2f}"
    return f"-{text}" if amount < 0 else text


def _date_text(day: date | None) -> str:
    return "" if day is None else day.strftime("%m/%d/%Y")


# Date Moved has been recorded since 2026; earlier disposals are Pre-Tracking History.
DATE_MOVED_RECORDED_FROM = date(2026, 1, 1)
_DISPOSED = {"Sold", "Sold via Whatnot", "Traded", "Ripped", "Lost"}


def _sold_in_tracking(rec: _Record) -> bool:
    return rec.status.startswith("Sold") and rec.moved >= DATE_MOVED_RECORDED_FROM


def _plant(sim: _Simulation, records: list[_Record]) -> None:
    """Mark rows to carry the data problems the real ledger is known to have."""
    p = sim.profile

    def mark(rule, eligible, share: float | None = None, count: int | None = None):
        pool = [r for r in records if r.plant is None and eligible(r)]
        k = count if count is not None else round(share * len(pool))
        chosen = sim.rng.sample(pool, min(k, len(pool)))
        for r in chosen:
            r.plant = rule
        return chosen

    mark("sold_without_price", _sold_in_tracking, p.sold_without_price_share)
    for r in mark("rounding", _sold_in_tracking, p.rounding_share):
        r.profit_error = sim.rng.choice([CENT, -CENT])
    mark(
        "disposed_without_date",
        lambda r: (
            r.status in _DISPOSED
            and r.moved >= DATE_MOVED_RECORDED_FROM
            and r.acquired >= DATE_MOVED_RECORDED_FROM
        ),
        p.disposed_without_date_share,
    )
    for r in mark("ignored_sell_price", lambda r: r.status == "Traded", p.ignored_sell_price_share):
        r.stray_sell = sim.money(p.cost[EntryKind.SINGLE])
    mark("blank_type", lambda r: True, count=max(1, p.entries * p.blank_type_per_1000 // 1000))


def _written_date_moved(rec: _Record) -> date | None:
    if rec.moved is None or rec.moved < DATE_MOVED_RECORDED_FROM:
        return None
    return None if rec.plant == "disposed_without_date" else rec.moved


def _written_sell_price(rec: _Record) -> Decimal | None:
    if rec.plant == "sold_without_price":
        return None
    return rec.sell if rec.sell is not None else rec.stray_sell


def _expected_issues(rec: _Record) -> list[str]:
    """The Issues the importer should report for this row (Rule names in ingest.py)."""
    if rec.plant == "blank_type":
        return ["invalid_cell"]
    if rec.plant == "sold_without_price":
        return ["sold_without_price"]
    issues = []
    if rec.status in _DISPOSED and _written_date_moved(rec) is None:
        before = rec.acquired < DATE_MOVED_RECORDED_FROM
        issues.append("pre_tracking_history" if before else "disposed_without_date")
    if rec.plant == "ignored_sell_price":
        issues.append("ignored_sell_price")
    return issues


def _row(rec: _Record, row_id: str) -> dict[str, str]:
    sell = _written_sell_price(rec)
    return {
        "Name / Set": rec.name,
        "Date Acquired": _date_text(rec.acquired),
        "Date Moved": _date_text(_written_date_moved(rec)),
        "ID": row_id,
        "My Cost": _money_text(rec.cost),
        "Notes": "",
        # Notion's formula: Sell Price (blank counts as 0) minus My Cost.
        "Profit": _money_text((sell or 0) - rec.cost + rec.profit_error),
        "Sell Price": "" if sell is None else _money_text(sell),
        "Status": rec.status,
        "Type": "" if rec.plant == "blank_type" else rec.type,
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
    records: list[_Record], profile: BusinessProfile
) -> tuple[dict[int, Decimal], dict[str, Decimal]]:
    """Realized Profit per year and Inventory Value per state, as the ledger records them.

    Rows the importer cannot use (a blank Type, Sold with no price) count for
    nothing, and undated disposals fall in no year.
    """
    years = range(profile.start.year, profile.end.year + 1)
    profit = dict.fromkeys(years, Decimal("0.00"))
    inventory = dict.fromkeys(dict.fromkeys(_HELD.values()), Decimal("0.00"))
    for r in records:
        if r.plant in ("blank_type", "sold_without_price"):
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
    ordered: list[_Record | None] = sorted(sim.records, key=lambda r: (r.acquired, r.seq))
    _plant(sim, [r for r in ordered if r is not None])

    p = sim.profile
    empties = max(1, p.entries * p.empty_rows_per_1000 // 1000)
    for slot in sorted(sim.rng.sample(range(len(ordered) + 1), empties), reverse=True):
        ordered.insert(slot, None)

    rows, issues, empty_rows, rounding = [], [], [], []
    for number, rec in enumerate(ordered, start=1):
        row_id = str(number)
        if rec is None:
            rows.append(_empty_row(row_id))
            empty_rows.append(row_id)
            continue
        rows.append(_row(rec, row_id))
        issues.extend((row_id, rule) for rule in _expected_issues(rec))
        if rec.plant == "rounding":
            rounding.append(row_id)

    profit, inventory = _totals(sim.records, p)
    answers = AnswerKey(
        cash_invested=sim.cash_invested,
        realized_profit=profit,
        inventory_value=inventory,
        issues=tuple(issues),
        empty_rows=tuple(empty_rows),
        rounding=tuple(rounding),
    )
    return GeneratedLedger(rows, answers)
