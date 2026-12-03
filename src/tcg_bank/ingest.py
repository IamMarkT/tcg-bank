"""Turning rows of the Notion ledger export into domain Entries.

The ledger is read-only: nothing here fixes data. Rows that break a rule are
reported as issues instead (see the data-quality report).
"""

import csv
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator

from tcg_bank.domain import (
    Disposal,
    Entry,
    EntryKind,
    LedgerStatus,
    State,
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


@dataclass(frozen=True)
class Issue:
    """A data-quality problem found in one ledger row."""

    row_id: str
    rule: str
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
    for raw in rows:
        if _is_blank(raw):
            continue
        try:
            row = LedgerRow.model_validate(raw)
        except ValidationError as error:
            result.issues.append(Issue(raw.get("ID", "?"), "invalid_cell", _describe(error)))
            continue

        if row.status.disposal == Disposal.SOLD and row.sell_price is None:
            result.issues.append(
                Issue(row.id, "sold_without_price", "Sold but no Sell Price; left out")
            )
            continue

        if row.status.state == State.DISPOSED and row.date_moved is None:
            result.issues.append(
                Issue(row.id, "disposed_without_date", "Disposed but no Date Moved; in no period")
            )

        sold = row.status.disposal == Disposal.SOLD
        if not sold and row.sell_price:  # a non-zero amount on a row that wasn't sold
            result.issues.append(
                Issue(row.id, "ignored_sell_price", f"Sell Price {row.sell_price} on an unsold row")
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


def read_ledger_csv(path: Path) -> ImportResult:
    """Parse a Notion CSV export of the ledger."""
    # utf-8-sig drops the byte-order mark Notion writes at the start of the file.
    with open(path, encoding="utf-8-sig", newline="") as f:
        return parse_ledger(csv.DictReader(f))
