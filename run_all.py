"""Rebuild the whole project from source:  python run_all.py

generate synthetic data -> clean/validate/load SQLite -> run SQL queries -> export Power BI CSVs
-> build Excel workbook -> run tests.  (Real-data files in data/raw/real/ are picked up automatically.)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("Generate synthetic data", ["src/generate_synthetic.py"]),
    ("Clean, validate and load database", ["src/build_db.py"]),
    ("Run SQL reporting queries", ["src/run_queries.py"]),
    ("Export Power BI CSVs", ["src/export_bi.py"]),
    ("Write Power BI reconciliation targets", ["src/make_reconciliation.py"]),
    ("Generate data dictionary", ["src/make_data_dictionary.py"]),
    ("Build Excel workbook", ["src/build_workbook.py"]),
    ("Run tests", ["-m", "pytest", "-q", "tests"]),
]

for name, args in STEPS:
    print(f"\n=== {name} ===", flush=True)
    r = subprocess.run([sys.executable, *args], cwd=ROOT)
    if r.returncode:
        sys.exit(f"Step failed: {name}")
print("\nAll steps completed.")
