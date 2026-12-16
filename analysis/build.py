"""Build the portfolio dataset with Python and SQLite, using the standard library."""
import argparse
import csv
import json
import sqlite3
import tempfile
from pathlib import Path

from feeds import FEEDS, MONTHS, SEED, generate, normalized_rows

ANALYSIS = Path(__file__).resolve().parent
PROJECT = ANALYSIS.parent
REASONS = (
    "duplicate_id", "missing_id", "invalid_amount", "unknown_status",
    "invalid_received_time", "invalid_settlement_time",
)


def build(directory, row_count, output):
    raw = directory / "raw"
    generate(raw, row_count)
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        db = sqlite3.connect(Path(scratch) / "payments.sqlite")
        try:
            db.row_factory = sqlite3.Row
            db.execute("""
                CREATE TABLE staging (
                    market TEXT, source_row INTEGER, payment_id TEXT, received_utc TEXT,
                    settled_utc TEXT, has_settlement INTEGER, amount_minor INTEGER,
                    currency TEXT, status TEXT, PRIMARY KEY (market, source_row)
                ) WITHOUT ROWID
            """)
            db.executemany("INSERT INTO staging VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           normalized_rows(raw))
            db.executescript((ANALYSIS / "quality.sql").read_text())
            rows = [dict(row) for row in db.execute((ANALYSIS / "metrics.sql").read_text())]
        finally:
            db.close()

    if sum(row["received"] for row in rows) != row_count:
        raise ValueError("Source row count failed reconciliation")
    for row in rows:
        if not (row["received"] == row["accepted"] + row["quarantined"]
                and row["accepted"] == row["settled"] + row["failed"]
                and row["quarantined"] == sum(row[key] for key in REASONS)
                and 0 <= row["on_time"] <= row["settled"]):
            raise ValueError(f"Metrics failed reconciliation for {row['market']} {row['month']}")

    dashboard = {"rows": rows, "months": MONTHS, "markets": tuple(FEEDS), "seed": SEED}
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        temp = Path(temp)
        (temp / "data.js").write_text(
            "window.PAYMENTS_DATA = " + json.dumps(dashboard, separators=(",", ":")) + ";\n",
            encoding="utf-8",
        )
        with (temp / "monthly-metrics.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        for name in ("data.js", "monthly-metrics.csv"):
            (temp / name).replace(output / name)

    accepted = sum(row["accepted"] for row in rows)
    print(f"{row_count:,} received | {accepted:,} accepted | {row_count - accepted:,} quarantined")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=1_000_000)
    parser.add_argument("--work-dir", type=Path, default=PROJECT / "work")
    parser.add_argument("--output", type=Path, default=PROJECT / "docs")
    args = parser.parse_args()
    if args.rows < 1:
        parser.error("--rows must be at least 1")
    build(args.work_dir, args.rows, args.output)
