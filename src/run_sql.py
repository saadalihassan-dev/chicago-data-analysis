"""Run the SQL layer against outputs/cps.db and save results to CSV.

Usage:
    python src/run_sql.py
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "outputs" / "cps.db"
SQL_FILE = ROOT / "sql" / "queries.sql"
OUT = ROOT / "outputs"

NAMES = ["sql_q2_network_shares", "sql_q4_zip_concentration",
         "sql_q5_hs_rank_in_network", "sql_q3_income_bands"]


def split_queries(sql_text: str) -> list[str]:
    """Split a .sql file into statements (comments preserved per statement)."""
    statements = []
    buf = []
    for line in sql_text.splitlines():
        buf.append(line)
        if line.rstrip().endswith(";"):
            statements.append("\n".join(buf))
            buf = []
    return [s for s in statements if "SELECT" in s.upper()]


def main() -> None:
    if not DB.exists():
        sys.exit("outputs/cps.db not found — run src/analysis.py first.")
    queries = split_queries(SQL_FILE.read_text())
    assert len(queries) == len(NAMES), f"expected {len(NAMES)} queries, got {len(queries)}"
    with sqlite3.connect(DB) as conn:
        for name, q in zip(NAMES, queries):
            result = pd.read_sql_query(q, conn)
            path = OUT / f"{name}.csv"
            result.to_csv(path, index=False)
            print(f"\n== {name} ({len(result)} rows) -> {path.name} ==")
            print(result.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
