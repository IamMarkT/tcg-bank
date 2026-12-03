"""Phase 2, seam 2: reading the Notion CSV export from disk."""

from tcg_bank.ingest import read_ledger_csv

# Two rows in the export's own format: a Sold Single and an unsold Slab.
EXPORT = """\
Name / Set,Date Acquired,Date Moved,ID,My Cost,Notes,Profit,Sell Price,Status,Type
Jolteon ex - Prismatic Evolution,09/11/2025,01/10/2026,3,$95.83,Show buy,$74.17,$170.00,Sold,Singles
"Victini - 171/086 - SV: Black Bolt (BLK)",08/12/2025,,23,"$1,302.48",,-$302.48,,Inventory,Slabs
"""


def test_reads_a_notion_export_including_its_byte_order_mark(tmp_path):
    path = tmp_path / "the_bank.csv"
    path.write_text(EXPORT, encoding="utf-8-sig")  # Notion starts the file with a BOM

    result = read_ledger_csv(path)

    assert [(e.id, e.name) for e in result.entries] == [
        ("3", "Jolteon ex - Prismatic Evolution"),
        ("23", "Victini - 171/086 - SV: Black Bolt (BLK)"),
    ]
    assert result.issues == []
