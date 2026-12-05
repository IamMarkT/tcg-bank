"""Turning rows of the Notion ledger export into domain Entries.

The ledger is read-only: nothing here fixes data. Rows that break a rule are
reported as issues instead (see the data-quality report).
"""

import csv
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator

from tcg_bank.domain import (
    Disposal,
    Entry,
    EntryKind,
    LedgerStatus,
    State,
    realized_profit,
    status_from_ledger,
)


def _parse_money(value: str) -> Decimal:
    """'$1,234.56' or '-$302.48' -> Decimal."""
    try:
        return Decimal(value.replace("$", "").replace(",", ""))
    except InvalidOperation:
        # pydantic only turns ValueError into a validation error.
        raise ValueError(f"not a money amount: {value!r}") from None


def _parse_date(value: str) -> date:
    """'09/11/2025' (MM/DD/YYYY) -> date. strptime raises ValueError itself."""
    return datetime.strptime(value, "%m/%d/%Y").date()


def _blank_is_none[T](parse: Callable[[str], T]) -> Callable[[str], T | None]:
    """Wrap a parser so an empty cell means 'no value' instead of an error."""
    return lambda value: None if value.strip() == "" else parse(value)


Money = Annotated[Decimal, BeforeValidator(_parse_money)]
OptionalMoney = Annotated[Decimal | None, BeforeValidator(_blank_is_none(_parse_money))]
OptionalDate = Annotated[date | None, BeforeValidator(_blank_is_none(_parse_date))]


class LedgerRow(BaseModel):
    """One row of the CSV export, with each column checked and converted.

    Aliases are the CSV's column headers; columns not listed here (Notes,
    Profit, ...) are ignored.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    id: str = Field(alias="ID")
    name: str = Field(alias="Name / Set")
    type: str = Field(alias="Type")
    status: Annotated[LedgerStatus, BeforeValidator(status_from_ledger)] = Field(alias="Status")
    my_cost: Money = Field(alias="My Cost")
    sell_price: OptionalMoney = Field(alias="Sell Price")
    date_acquired: OptionalDate = Field(alias="Date Acquired")
    date_moved: OptionalDate = Field(alias="Date Moved")

    @field_validator("type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        if value not in _KINDS:
            raise ValueError(f"unknown Type {value!r}; set it in Notion")
        return value


_KINDS = {
    "Singles": EntryKind.SINGLE,
    "Slabs": EntryKind.SLAB,
    "Sealed": EntryKind.SEALED,
    "Lot": EntryKind.LOT,
    "Supplies": EntryKind.EXPENSE,
    "Subscription": EntryKind.EXPENSE,
    "Table Fees": EntryKind.EXPENSE,
}


# Date Moved has been recorded since this date (see Pre-Tracking History in CONTEXT.md).
TRACKING_STARTED = date(2026, 1, 1)


class Rule(StrEnum):
    """Why a ledger row was reported."""

    INVALID_CELL = "invalid_cell"
    DUPLICATE_ID = "duplicate_id"
    SOLD_WITHOUT_PRICE = "sold_without_price"
    DISPOSED_WITHOUT_DATE = "disposed_without_date"
    IGNORED_SELL_PRICE = "ignored_sell_price"
    # Not a mistake to fix: reported so these Items are accounted for.
    PRE_TRACKING_HISTORY = "pre_tracking_history"


@dataclass(frozen=True)
class Issue:
    """A data-quality problem found in one ledger row."""

    row_id: str
    rule: Rule
    message: str


@dataclass
class ImportResult:
    entries: list[Entry] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def _describe(error: ValidationError) -> str:
    """'Type: unknown Type ''; set it in Notion' — one line per bad cell."""
    return "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors())


# Notion fills these in on every row, even one nobody typed into.
_AUTO_FILLED = {"ID", "Status", "Formula", "Profit", "Sorter", "Last edited time"}


def _is_blank(raw: Mapping[str, str]) -> bool:
    return all(not value.strip() for column, value in raw.items() if column not in _AUTO_FILLED)


def parse_ledger(rows: Iterable[Mapping[str, str]]) -> ImportResult:
    """Turn ledger rows into Entries, reporting rows that break a rule as Issues."""
    result = ImportResult()
    seen_ids: set[str] = set()
    for raw in rows:
        if _is_blank(raw):
            continue
        try:
            row = LedgerRow.model_validate(raw)
        except ValidationError as error:
            result.issues.append(Issue(raw.get("ID", "?"), Rule.INVALID_CELL, _describe(error)))
            continue

        if row.id in seen_ids:
            result.issues.append(Issue(row.id, Rule.DUPLICATE_ID, "ID already used; left out"))
            continue
        seen_ids.add(row.id)

        if row.status.disposal == Disposal.SOLD and row.sell_price is None:
            result.issues.append(
                Issue(row.id, Rule.SOLD_WITHOUT_PRICE, "Sold but no Sell Price; left out")
            )
            continue

        if row.status.state == State.DISPOSED and row.date_moved is None:
            if row.date_acquired is not None and row.date_acquired < TRACKING_STARTED:
                result.issues.append(
                    Issue(row.id, Rule.PRE_TRACKING_HISTORY, "Disposed before 2026; in no period")
                )
            else:
                result.issues.append(
                    Issue(
                        row.id,
                        Rule.DISPOSED_WITHOUT_DATE,
                        "Disposed but no Date Moved; in no period",
                    )
                )

        sold = row.status.disposal == Disposal.SOLD
        if not sold and row.sell_price:  # a non-zero amount on a row that wasn't sold
            result.issues.append(
                Issue(
                    row.id, Rule.IGNORED_SELL_PRICE, f"Sell Price {row.sell_price} on an unsold row"
                )
            )

        result.entries.append(
            Entry(
                id=row.id,
                name=row.name,
                kind=_KINDS[row.type],
                status=row.status,
                cost_basis=row.my_cost,
                sale_proceeds=row.sell_price if sold else None,
                date_acquired=row.date_acquired,
                date_moved=row.date_moved,
            )
        )
    return result


def read_ledger_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a Notion CSV export, unparsed."""
    # utf-8-sig drops the byte-order mark Notion writes at the start of the file.
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_ledger_csv(path: Path) -> ImportResult:
    """Parse a Notion CSV export of the ledger."""
    return parse_ledger(read_ledger_rows(path))


@dataclass(frozen=True)
class GapLine:
    """One cause of the difference between Notion's Profit and Realized Profit."""

    cause: str
    amount: Decimal
    row_ids: tuple[str, ...]


@dataclass(frozen=True)
class ProfitGap:
    notion_total: Decimal
    computed_total: Decimal
    lines: tuple[GapLine, ...]


_PROFIT_BEARING = {Disposal.SOLD, Disposal.LOST}
_ONE_CENT = Decimal("0.01")


def _notion_profit(raw: Mapping[str, str], start: date, end: date) -> Decimal | None:
    """Notion's stored Profit for a row that should carry profit in the period, else None."""
    try:
        status = status_from_ledger(raw["Status"])
        moved = _parse_date(raw["Date Moved"])
    except ValueError:
        return None
    if status.disposal not in _PROFIT_BEARING or not start <= moved <= end:
        return None
    return _parse_money(raw["Profit"])


def _cause_of(entry: Entry, difference: Decimal) -> str:
    """Why an imported row's Realized Profit differs from Notion's stored Profit."""
    if not entry.is_item:
        return "not_an_item"
    if abs(difference) <= _ONE_CENT:
        return "rounding"
    return "stored_profit_differs"


def profit_gap(rows: Iterable[Mapping[str, str]], start: date, end: date) -> ProfitGap:
    """Reconcile Notion's stored Profit with Realized Profit (ADR-0001) for a period.

    notion_total + the amounts of all lines == computed_total.
    """
    rows = list(rows)
    imported = parse_ledger(rows)
    entries = {e.id: e for e in imported.entries}
    drop_reasons = {i.row_id: i.rule for i in imported.issues if i.row_id not in entries}

    notion_total = Decimal("0")
    by_cause: dict[str, list[tuple[str, Decimal]]] = {}
    for raw in rows:
        stored = _notion_profit(raw, start, end)
        if stored is None:
            continue
        notion_total += stored
        row_id = raw["ID"]
        if row_id in drop_reasons:
            by_cause.setdefault(drop_reasons[row_id], []).append((row_id, -stored))
            continue
        entry = entries[row_id]
        difference = realized_profit([entry], start, end) - stored
        if difference:
            by_cause.setdefault(_cause_of(entry, difference), []).append((row_id, difference))

    lines = tuple(
        GapLine(
            cause, sum((amount for _, amount in found), Decimal("0")), tuple(i for i, _ in found)
        )
        for cause, found in by_cause.items()
    )
    return ProfitGap(
        notion_total=notion_total,
        computed_total=realized_profit(entries.values(), start, end),
        lines=lines,
    )
