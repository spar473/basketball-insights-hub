"""Run every named query in sql/analysis.sql and save the results to reports/query_results/.

Run: python src/run_queries.py
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "insights.sqlite"
OUT = ROOT / "reports" / "query_results"


def parse_queries(text: str) -> dict[str, str]:
    parts = re.split(r"^-- name:\s*(\S+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run_all(db: Path = DB) -> dict[str, pd.DataFrame]:
    queries = parse_queries((ROOT / "sql" / "analysis.sql").read_text())
    con = sqlite3.connect(db)
    results = {name: pd.read_sql_query(sql, con) for name, sql in queries.items()}
    con.close()
    return results


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results = run_all()
    for name, df in results.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"Ran {len(results)} queries -> {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
