"""Phase 3, seam 2: reading the newest snapshot back as domain Entries."""

from datetime import date
from decimal import Decimal

from factories import EXPORT, write_export
from sqlmodel import Session

from tcg_bank.domain import Disposal
from tcg_bank.ingest import read_ledger_csv
from tcg_bank.storage import connect, latest_entries, latest_issues, store_import


def test_entries_come_back_exactly_as_they_were_stored(tmp_path):
    path = write_export(tmp_path)
    with Session(connect("sqlite://")) as session:
        store_import(session, path)
        stored = latest_entries(session)

    assert stored == read_ledger_csv(path).entries
    victini = next(e for e in stored if e.id == "23")
    assert victini.cost_basis == Decimal("1302.48")  # not a float like 1302.4800000000002
    assert victini.date_acquired == date(2025, 8, 12)
    assert victini.date_moved is None


def test_issues_come_back_exactly_as_they_were_found(tmp_path):
    path = write_export(tmp_path)
    with Session(connect("sqlite://")) as session:
        store_import(session, path)
        stored = latest_issues(session)

    assert [(i.row_id, i.rule) for i in stored] == [("41", "sold_without_price")]
    assert stored == read_ledger_csv(path).issues


def test_a_later_export_becomes_latest_and_the_earlier_one_is_kept(tmp_path):
    victini_sold = EXPORT.replace(
        '08/12/2025,,23,"$1,302.48",,-$302.48,,Inventory,Slabs',
        '08/12/2025,03/01/2026,23,"$1,302.48",,$97.52,"$1,400.00",Sold,Slabs',
    )
    january = write_export(tmp_path, name="january.csv")
    march = write_export(tmp_path, victini_sold, name="march.csv")

    with Session(connect("sqlite://")) as session:
        first = store_import(session, january)
        store_import(session, march)
        victini = next(e for e in latest_entries(session) if e.id == "23")
        again = store_import(session, january)

    assert victini.status.disposal == Disposal.SOLD
    assert victini.sale_proceeds == Decimal("1400.00")
    assert again.is_new is False
    assert again.snapshot_id == first.snapshot_id
