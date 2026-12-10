"""Phase 4, seam 1: generating a synthetic ledger with an answer key."""

from datetime import date
from decimal import Decimal

from tcg_bank.domain import EntryKind, State, inventory_value, realized_profit
from tcg_bank.ingest import parse_ledger, profit_gap
from tcg_bank.synthetic import BusinessProfile, generate_ledger

SMALL = BusinessProfile(entries=300)


def test_the_same_seed_gives_the_same_ledger():
    first = generate_ledger(seed=7, profile=SMALL)

    assert first == generate_ledger(seed=7, profile=SMALL)
    assert first.rows != generate_ledger(seed=8, profile=SMALL).rows
    assert len(first.rows) >= 300


def test_every_kind_of_row_in_the_real_ledger_appears():
    rows = generate_ledger(seed=1).rows

    statuses = {r["Status"] for r in rows}
    assert statuses == {
        "Inventory",
        "NULL",
        "Ready to be Graded",
        "In-Grading (Fees not included)",
        "Personal Collection",
        "Sold",
        "Sold via Whatnot",
        "Traded",
        "Ripped",
        "Lost",
        "Complete",
    }
    assert {r["Type"] for r in rows} >= {
        "Singles",
        "Slabs",
        "Sealed",
        "Lot",
        "Supplies",
        "Subscription",
        "Table Fees",
    }
    assert any(r["My Cost"] == "$0.00" and r["Type"] != "Lot" for r in rows)  # Zeroed Out


def dollars(text):
    return Decimal(text.replace("$", "").replace(",", "")) if text else Decimal("0")


def test_trades_rips_and_lots_pass_basis_on_without_creating_or_losing_any():
    ledger = generate_ledger(seed=3, profile=SMALL)

    # Basis on a Traded or Ripped row lives on in the Items it became.
    kept = sum(
        dollars(r["My Cost"]) for r in ledger.rows if r["Status"] not in ("Traded", "Ripped")
    )
    assert kept == ledger.answers.cash_invested


def test_importing_finds_exactly_the_planted_problems():
    ledger = generate_ledger(seed=5)
    answers = ledger.answers

    result = parse_ledger(ledger.rows)

    assert sorted((i.row_id, i.rule) for i in result.issues) == sorted(answers.issues)
    assert {rule for _, rule in answers.issues} == {
        "invalid_cell",
        "sold_without_price",
        "ignored_sell_price",
        "disposed_without_date",
        "pre_tracking_history",
    }
    imported = {e.id for e in result.entries}
    assert answers.empty_rows and imported.isdisjoint(answers.empty_rows)

    gap = profit_gap(ledger.rows, date(2026, 1, 1), date(2026, 12, 31))
    [rounding] = [line for line in gap.lines if line.cause == "rounding"]
    assert sorted(rounding.row_ids) == sorted(answers.rounding)


def test_the_answer_key_lists_the_unverified_sealed_items():
    ledger = generate_ledger(seed=11)

    entries = parse_ledger(ledger.rows).entries

    unverified = [e for e in entries if e.status.state == State.UNVERIFIED]
    assert sorted(ledger.answers.unverified) == sorted(e.id for e in unverified)
    assert len(unverified) >= 5  # common enough for the agent to have something to flag
    assert all(e.kind == EntryKind.SEALED for e in unverified)
    assert all(e.date_acquired < date(2026, 1, 1) for e in unverified)  # before tracking


def test_profit_and_inventory_from_the_import_match_the_answer_key():
    ledger = generate_ledger(seed=9)
    answers = ledger.answers

    entries = parse_ledger(ledger.rows).entries

    assert set(answers.realized_profit) == {2024, 2025, 2026}
    for year, expected in answers.realized_profit.items():
        assert realized_profit(entries, date(year, 1, 1), date(year, 12, 31)) == expected
    assert answers.realized_profit[2026] != 0  # 2024 and 2025 are Pre-Tracking History
    assert {state.value: value for state, value in inventory_value(entries).items()} == (
        answers.inventory_value
    )
