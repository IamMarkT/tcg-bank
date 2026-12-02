"""Seam 1: turning the ledger's Status words into domain states."""

import pytest

from tcg_bank.domain import Disposal, SalesChannel, State, status_from_ledger


@pytest.mark.parametrize(
    ("label", "state"),
    [
        ("Ready to be Graded", State.GRADING_PIPELINE),
        ("In-Grading (Fees not included)", State.GRADING_PIPELINE),
        ("Personal Collection", State.HOLDING),
        ("Sold", State.DISPOSED),
        ("Sold via Whatnot", State.DISPOSED),
        ("Traded", State.DISPOSED),
        ("Ripped", State.DISPOSED),
        ("Lost", State.DISPOSED),
        ("Complete", State.COMPLETE),
    ],
)
def test_every_ledger_label_maps_to_its_state(label, state):
    assert status_from_ledger(label).state == state


def test_inventory_label_is_inventory():
    assert status_from_ledger("Inventory").state == State.INVENTORY


@pytest.mark.parametrize(
    ("label", "disposal"),
    [
        ("Sold", Disposal.SOLD),
        ("Sold via Whatnot", Disposal.SOLD),
        ("Traded", Disposal.TRADED),
        ("Ripped", Disposal.RIPPED),
        ("Lost", Disposal.LOST),
    ],
)
def test_disposed_labels_say_how_the_item_left(label, disposal):
    assert status_from_ledger(label).disposal == disposal


def test_sold_via_whatnot_records_the_sales_channel():
    assert status_from_ledger("Sold via Whatnot").sales_channel == SalesChannel.WHATNOT


def test_plain_sold_has_unknown_sales_channel():
    assert status_from_ledger("Sold").sales_channel is None


def test_states_other_than_disposed_have_no_disposal():
    assert status_from_ledger("Inventory").disposal is None


def test_unknown_label_is_rejected_by_name():
    with pytest.raises(ValueError, match="Invetory"):
        status_from_ledger("Invetory")


def test_null_label_is_unverified():
    # Sealed product recorded before tracking began, not yet confirmed owned.
    assert status_from_ledger("NULL").state == State.UNVERIFIED
