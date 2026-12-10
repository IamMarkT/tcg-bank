"""Writing a generated ledger to disk, as Notion would, with its answer key beside it."""

import csv
import json
from dataclasses import asdict
from pathlib import Path

from tcg_bank.synthetic.simulate import COLUMNS, GeneratedLedger


def answers_path(csv_path: Path) -> Path:
    """demo.csv -> demo.answers.json"""
    return csv_path.with_suffix(".answers.json")


def write_generated(ledger: GeneratedLedger, csv_path: Path, seed: int) -> Path:
    """Write the CSV (with Notion's byte-order mark) and its answer key; return the key's path."""
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(ledger.rows)

    key = {"seed": seed} | asdict(ledger.answers)
    key["issues"] = [{"row_id": row_id, "rule": rule} for row_id, rule in ledger.answers.issues]
    path = answers_path(csv_path)
    path.write_text(json.dumps(key, indent=2, default=str) + "\n")
    return path
