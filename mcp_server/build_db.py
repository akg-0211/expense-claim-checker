"""Build data/expenses.db from the CSV files.

The MCP server needs a database to read. SQLite is one file and ships inside
Python. The .db is rebuilt from the CSVs, so the CSVs stay the source of truth.
"""
import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB_PATH = DATA / "expenses.db"

TABLES = {
    "employees": DATA / "employees.csv",
    "past_claims": DATA / "past_claims.csv",
}


def load(con, table, csv_path):
    """Create one table from a CSV, using whatever columns the CSV has."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames
        rows = list(reader)

    cols_sql = ", ".join(f'"{c}" TEXT' for c in columns)
    con.execute(f'DROP TABLE IF EXISTS "{table}"')
    con.execute(f'CREATE TABLE "{table}" ({cols_sql})')

    placeholders = ", ".join("?" for _ in columns)
    con.executemany(
        f'INSERT INTO "{table}" VALUES ({placeholders})',
        [[r[c] for c in columns] for r in rows],
    )
    return columns, len(rows)


def main():
    DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(DB_PATH)
    for table, csv_path in TABLES.items():
        columns, n = load(con, table, csv_path)
        print(f"{table}: {n} rows")
        print(f"  columns: {', '.join(columns)}")
    con.commit()
    con.close()
    print(f"\nwritten: {DB_PATH}")


if __name__ == "__main__":
    main()