"""Saving imports of the ledger to SQLite, one Snapshot per import.

Snapshots are never edited after they're saved, so the history of the ledger
is the list of Snapshots.
"""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Engine, UniqueConstraint
from sqlmodel import Field, Session, SQLModel, create_engine, func, select

from tcg_bank.domain import Disposal, Entry, EntryKind, LedgerStatus, SalesChannel, State
from tcg_bank.ingest import Issue, Rule, read_ledger_csv


class Snapshot(SQLModel, table=True):
    """The ledger as it stood in one CSV export."""

    id: int | None = Field(default=None, primary_key=True)
    imported_at: datetime
    file_sha256: str = Field(index=True, unique=True)
    entry_count: int


class StoredEntry(SQLModel, table=True):
    """One Entry as it stood in one Snapshot.

    Money is stored as text because SQLite has no exact decimal type: a REAL
    column would turn $1,302.48 into a float.
    """

    __table_args__ = (UniqueConstraint("snapshot_id", "entry_id"),)

    snapshot_id: int = Field(foreign_key="snapshot.id", primary_key=True)
    position: int = Field(primary_key=True)  # order in the export
    entry_id: str = Field(index=True)  # the Notion ID
    name: str
    kind: str
    state: str
    disposal: str | None
    sales_channel: str | None
    cost_basis: str
    sale_proceeds: str | None
    date_acquired: date | None
    date_moved: date | None


class StoredIssue(SQLModel, table=True):
    """One Issue found in one Snapshot."""

    snapshot_id: int = Field(foreign_key="snapshot.id", primary_key=True)
    position: int = Field(primary_key=True)  # order found
    row_id: str = Field(index=True)  # the Notion ID
    rule: str = Field(index=True)
    message: str


def _to_stored(entry: Entry, snapshot_id: int, position: int) -> StoredEntry:
    return StoredEntry(
        snapshot_id=snapshot_id,
        position=position,
        entry_id=entry.id,
        name=entry.name,
        kind=entry.kind,
        state=entry.status.state,
        disposal=entry.status.disposal,
        sales_channel=entry.status.sales_channel,
        cost_basis=str(entry.cost_basis),
        sale_proceeds=None if entry.sale_proceeds is None else str(entry.sale_proceeds),
        date_acquired=entry.date_acquired,
        date_moved=entry.date_moved,
    )


def _optional[T](convert: Callable[[str], T], value: str | None) -> T | None:
    return None if value is None else convert(value)


def _to_entry(stored: StoredEntry) -> Entry:
    return Entry(
        id=stored.entry_id,
        name=stored.name,
        kind=EntryKind(stored.kind),
        status=LedgerStatus(
            state=State(stored.state),
            disposal=_optional(Disposal, stored.disposal),
            sales_channel=_optional(SalesChannel, stored.sales_channel),
        ),
        cost_basis=Decimal(stored.cost_basis),
        sale_proceeds=_optional(Decimal, stored.sale_proceeds),
        date_acquired=stored.date_acquired,
        date_moved=stored.date_moved,
    )


def connect(url: str) -> Engine:
    """Open the database at url, creating any missing tables."""
    engine = create_engine(url)
    SQLModel.metadata.create_all(engine)
    return engine


@dataclass(frozen=True)
class ImportSummary:
    snapshot_id: int
    is_new: bool
    entry_count: int
    issue_counts: dict[str, int]


def _summary(session: Session, snapshot: Snapshot, is_new: bool) -> ImportSummary:
    """What a Snapshot holds, read from the database."""
    counts = session.exec(
        select(StoredIssue.rule, func.count())
        .where(StoredIssue.snapshot_id == snapshot.id)
        .group_by(StoredIssue.rule)
    )
    return ImportSummary(
        snapshot_id=snapshot.id,
        is_new=is_new,
        entry_count=snapshot.entry_count,
        issue_counts=dict(counts.all()),
    )


def store_import(session: Session, path: Path) -> ImportSummary:
    """Save the export at path as a new Snapshot, unless that exact file was saved before."""
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    existing = session.exec(select(Snapshot).where(Snapshot.file_sha256 == sha256)).first()
    if existing is not None:
        return _summary(session, existing, is_new=False)

    result = read_ledger_csv(path)
    snapshot = Snapshot(
        imported_at=datetime.now(UTC), file_sha256=sha256, entry_count=len(result.entries)
    )
    session.add(snapshot)
    session.flush()  # assigns snapshot.id
    session.add_all(_to_stored(e, snapshot.id, i) for i, e in enumerate(result.entries))
    session.add_all(
        StoredIssue(
            snapshot_id=snapshot.id, position=i, row_id=x.row_id, rule=x.rule, message=x.message
        )
        for i, x in enumerate(result.issues)
    )
    session.commit()
    return _summary(session, snapshot, is_new=True)


def _newest_snapshot_id():
    return select(func.max(Snapshot.id)).scalar_subquery()


def latest_entries(session: Session) -> list[Entry]:
    """The Entries of the newest Snapshot, in the order of the export."""
    rows = session.exec(
        select(StoredEntry)
        .where(StoredEntry.snapshot_id == _newest_snapshot_id())
        .order_by(StoredEntry.position)
    )
    return [_to_entry(r) for r in rows]


def latest_issues(session: Session) -> list[Issue]:
    """The Issues of the newest Snapshot, in the order they were found."""
    rows = session.exec(
        select(StoredIssue)
        .where(StoredIssue.snapshot_id == _newest_snapshot_id())
        .order_by(StoredIssue.position)
    )
    return [Issue(r.row_id, Rule(r.rule), r.message) for r in rows]
