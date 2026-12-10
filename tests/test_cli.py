"""The `tcg-bank` command line: import and generate."""

import codecs
import json
from datetime import date
from decimal import Decimal

import pytest
from factories import write_export

from tcg_bank.cli import main
from tcg_bank.domain import State, inventory_value, realized_profit
from tcg_bank.ingest import parse_ledger, profit_gap, read_ledger_rows


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("TCG_BANK_DB", str(path))
    return path


def test_import_reports_entries_issues_and_the_profit_reconciliation(tmp_path, capsys):
    exit_code = main(["import", str(write_export(tmp_path)), "--year", "2026"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Imported 2 entries" in out
    assert "sold_without_price: 1" in out
    # Notion: $74.17 (Jolteon) - $60.00 (Umbreon, no Sell Price) = $14.17.
    # Ours leaves Umbreon out: $74.17. The $60.00 is explained by that one row.
    assert "Realized Profit 2026: $74.17" in out
    assert "Notion's Profit: $14.17" in out
    assert "sold_without_price: +$60.00 (1 row)" in out


def test_pre_tracking_history_is_reported_apart_from_issues(tmp_path, capsys):
    export = write_export(
        tmp_path,
        "Name / Set,Date Acquired,Date Moved,ID,My Cost,Sell Price,Status,Type\n"
        "Pikachu - Base Set,03/02/2024,,7,$5.00,$12.00,Sold,Singles\n"
        "Eevee - Jungle,03/02/2024,,8,$4.00,,Traded,Singles\n",
    )

    main(["import", str(export)])

    out = capsys.readouterr().out
    assert "Pre-Tracking History: 2 Disposed Items with no Date Moved" in out
    assert "Issues:" not in out


def test_undated_disposal_acquired_in_2026_is_listed_as_an_issue(tmp_path, capsys):
    export = write_export(
        tmp_path,
        "Name / Set,Date Acquired,Date Moved,ID,My Cost,Sell Price,Status,Type\n"
        "Pikachu - Base Set,03/02/2024,,7,$5.00,$12.00,Sold,Singles\n"
        "Snorlax - Jungle,02/10/2026,,9,$8.00,$20.00,Sold,Singles\n",
    )

    main(["import", str(export)])

    out = capsys.readouterr().out
    assert "Pre-Tracking History: 1 Disposed Items with no Date Moved" in out
    assert "Issues:\n  disposed_without_date: 1" in out


def test_generate_writes_a_ledger_and_answer_key_that_import_cleanly(tmp_path, capsys):
    out = tmp_path / "demo.csv"

    assert main(["generate", "--seed", "42", "--entries", "500", "--out", str(out)]) == 0

    answers = json.loads((tmp_path / "demo.answers.json").read_text())
    assert answers["seed"] == 42
    assert out.read_bytes().startswith(codecs.BOM_UTF8)  # like a real Notion export
    capsys.readouterr()

    assert main(["import", str(out), "--year", "2026"]) == 0

    expected = Decimal(answers["realized_profit"]["2026"])
    assert f"Realized Profit 2026: ${expected:,.2f}" in capsys.readouterr().out


def test_a_generated_export_reads_back_to_every_total_in_its_answer_key(tmp_path):
    out = tmp_path / "demo.csv"
    main(["generate", "--seed", "13", "--out", str(out)])
    key = json.loads((tmp_path / "demo.answers.json").read_text())

    rows = read_ledger_rows(out)
    result = parse_ledger(rows)

    found = sorted([i.row_id, i.rule] for i in result.issues)
    assert found == sorted([i["row_id"], i["rule"]] for i in key["issues"])
    for year, expected in key["realized_profit"].items():
        start, end = date(int(year), 1, 1), date(int(year), 12, 31)
        assert realized_profit(result.entries, start, end) == Decimal(expected)
    inventory = inventory_value(result.entries)
    assert {state.value: inventory[state] for state in inventory} == {
        state: Decimal(value) for state, value in key["inventory_value"].items()
    }
    unverified = [e.id for e in result.entries if e.status.state == State.UNVERIFIED]
    assert sorted(unverified) == sorted(key["unverified"])
    [rounding] = [
        line
        for line in profit_gap(rows, date(2026, 1, 1), date(2026, 12, 31)).lines
        if line.cause == "rounding"
    ]
    assert sorted(rounding.row_ids) == sorted(key["rounding"])
    imported = {e.id for e in result.entries}
    assert key["empty_rows"] and imported.isdisjoint(key["empty_rows"])


def test_importing_the_same_export_again_saves_nothing_new(tmp_path, capsys):
    path = str(write_export(tmp_path))
    main(["import", path])
    capsys.readouterr()

    exit_code = main(["import", path])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Already imported as snapshot 1; nothing new saved" in out
    assert "Imported" not in out
