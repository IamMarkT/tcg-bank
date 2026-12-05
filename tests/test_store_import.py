"""Phase 3, seam 1: saving an import of the ledger as a snapshot."""

from factories import write_export
from sqlmodel import Session

from tcg_bank.storage import connect, store_import


def test_storing_a_new_export_reports_what_was_saved(tmp_path):
    with Session(connect("sqlite://")) as session:
        summary = store_import(session, write_export(tmp_path))

    assert summary.is_new is True
    assert summary.entry_count == 2
    assert summary.issue_counts == {"sold_without_price": 1}


def test_storing_the_same_export_twice_is_recognized(tmp_path):
    path = write_export(tmp_path)
    with Session(connect("sqlite://")) as session:
        first = store_import(session, path)
        second = store_import(session, path)

    assert second.is_new is False
    assert second.snapshot_id == first.snapshot_id
    assert second.entry_count == first.entry_count
