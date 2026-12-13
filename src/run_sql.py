"""Load the CSVs into an in-memory SQLite database and run sql/sales_ops_metrics.sql.

Run:  python src/run_sql.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

con = sqlite3.connect(":memory:")
for csv in sorted((ROOT / "data").glob("*.csv")):
    pd.read_csv(csv).to_sql(csv.stem, con, index=False)

sql = (ROOT / "sql" / "sales_ops_metrics.sql").read_text(encoding="utf-8")
blocks = [b.strip() for b in sql.split(";") if "SELECT" in b.upper()]
for block in blocks:
    title = next((l for l in block.splitlines() if l.startswith("-- ") and l[3:4].isdigit()), "-- query")
    query = "\n".join(l for l in block.splitlines() if not l.strip().startswith("--"))
    print("\n" + title[3:])
    print(pd.read_sql_query(query, con).head(12).to_string(index=False))
