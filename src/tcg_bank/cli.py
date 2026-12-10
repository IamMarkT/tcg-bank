"""The tcg-bank command line.

    uv run tcg-bank import the_bank.csv
    uv run tcg-bank generate --seed 42 --out demo.csv

The database lives at data/tcg_bank.db unless TCG_BANK_DB names another file.
"""

import argparse
import os
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlmodel import Session

from tcg_bank.ingest import ProfitGap, Rule, profit_gap, read_ledger_rows
from tcg_bank.storage import ImportSummary, connect, store_import
from tcg_bank.synthetic import BusinessProfile, generate_ledger
from tcg_bank.synthetic.export import write_generated

DEFAULT_DB = Path("data/tcg_bank.db")


def _database_path() -> Path:
    return Path(os.environ.get("TCG_BANK_DB", DEFAULT_DB))


def _money(amount: Decimal, sign: bool = False) -> str:
    text = f"${abs(amount):,.2f}"
    if amount < 0:
        return f"-{text}"
    return f"+{text}" if sign else text


def _print_summary(path: Path, summary: ImportSummary) -> None:
    if summary.is_new:
        snapshot = f"snapshot {summary.snapshot_id}"
        print(f"Imported {summary.entry_count} entries from {path.name} ({snapshot})")
    else:
        print(f"Already imported as snapshot {summary.snapshot_id}; nothing new saved")
    issues = dict(summary.issue_counts)
    pre_tracking = issues.pop(Rule.PRE_TRACKING_HISTORY, 0)
    if pre_tracking:
        print(f"Pre-Tracking History: {pre_tracking} Disposed Items with no Date Moved")
    if issues:
        print("Issues:")
        for rule, count in sorted(issues.items()):
            print(f"  {rule}: {count}")


def _print_gap(year: int, gap: ProfitGap) -> None:
    print(
        f"Realized Profit {year}: {_money(gap.computed_total)}"
        f" (Notion's Profit: {_money(gap.notion_total)})"
    )
    for line in gap.lines:
        rows = "row" if len(line.row_ids) == 1 else "rows"
        print(f"  {line.cause}: {_money(line.amount, sign=True)} ({len(line.row_ids)} {rows})")


def _import(path: Path, year: int) -> int:
    db = _database_path()
    db.parent.mkdir(parents=True, exist_ok=True)
    with Session(connect(f"sqlite:///{db}")) as session:
        summary = store_import(session, path)

    _print_summary(path, summary)
    gap = profit_gap(read_ledger_rows(path), date(year, 1, 1), date(year, 12, 31))
    _print_gap(year, gap)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tcg-bank")
    commands = parser.add_subparsers(dest="command", required=True)

    import_cmd = commands.add_parser("import", help="save a Notion CSV export as a Snapshot")
    import_cmd.add_argument("path", type=Path, help="the CSV exported from Notion")
    import_cmd.add_argument(
        "--year", type=int, default=date.today().year, help="year to reconcile profit for"
    )

    generate_cmd = commands.add_parser("generate", help="write a synthetic ledger export")
    generate_cmd.add_argument("--seed", type=int, default=42, help="same seed, same ledger")
    generate_cmd.add_argument("--entries", type=int, default=BusinessProfile.entries)
    generate_cmd.add_argument("--out", type=Path, default=Path("demo.csv"))

    args = parser.parse_args(argv)
    if args.command == "generate":
        return _generate(args.seed, args.entries, args.out)
    return _import(args.path, args.year)


def _generate(seed: int, entries: int, out: Path) -> int:
    ledger = generate_ledger(seed, BusinessProfile(entries=entries))
    key = write_generated(ledger, out, seed)
    print(f"Wrote {len(ledger.rows)} rows to {out} and the answer key to {key}")
    return 0
