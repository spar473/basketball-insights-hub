"""Adapters for REAL (non-synthetic) inputs in data/raw/real/.

Real data is kept in its own tables (dim_real_charity, fact_real_charity_return) and is never joined to the
synthetic registration data: a synthetic count divided by a real population would look real.

Charities Register annual returns
---------------------------------
data/raw/real/charities_returns_real.csv holds total income and total expenditure per annual return for
regional basketball charities, read from each charity's public page on https://register.charities.govt.nz/.
Every row starts as check_status = 'not_checked'; change it to 'checked' once you have compared the row with
the live register page. build_db.py prints how many rows are still unchecked.

Run on its own to validate the file:  python src/real_adapters.py
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "raw" / "real"
CHARITY_FILE = REAL / "charities_returns_real.csv"

CHARITY_COLS = ["charity_number", "charity_name", "region", "entity_type", "year_end",
                "total_income_nzd", "total_expenditure_nzd", "register_url", "retrieved_on", "check_status"]
DIM_COLS = ["charity_number", "charity_name", "region", "entity_type", "register_url"]
FACT_COLS = ["charity_number", "year_end", "total_income_nzd", "total_expenditure_nzd", "retrieved_on", "check_status"]
CHECK_VALUES = {"not_checked", "checked"}
POPULATION_FILE = REAL / "stats_nz_erp_region_age_sex.csv"
POPULATION_COLS = ["year", "region", "region_code", "age_group", "sex", "population", "is_provisional"]


class RealDataError(ValueError):
    """Raised when a real input file is not what the pipeline expects. Fail loudly: never load it quietly."""


def load_charity_returns(path: Path | None = None, today: date | None = None) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Return (dim_real_charity, fact_real_charity_return), or None if the file does not exist."""
    f = Path(path) if path else CHARITY_FILE
    if not f.exists():
        return None
    today = today or date.today()
    df = pd.read_csv(f, dtype={"charity_number": str})

    missing = [c for c in CHARITY_COLS if c not in df.columns]
    if missing:
        raise RealDataError(f"{f.name}: missing columns {missing}")
    if df.empty:
        raise RealDataError(f"{f.name}: no rows")

    df["year_end"] = pd.to_datetime(df["year_end"], errors="coerce")
    if df["year_end"].isna().any():
        raise RealDataError(f"{f.name}: unparseable year_end on rows {df.index[df['year_end'].isna()].tolist()}")
    if (df["year_end"].dt.date > today).any():
        raise RealDataError(f"{f.name}: a return has a year_end in the future (returns not yet filed must be left out)")

    for c in ["total_income_nzd", "total_expenditure_nzd"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        if df[c].isna().any():
            raise RealDataError(f"{f.name}: {c} has blank or non-numeric values (leave unfiled years out, do not enter 0)")
        if (df[c] < 0).any():
            raise RealDataError(f"{f.name}: {c} has negative values")
    if (df["total_income_nzd"] == 0).any():
        raise RealDataError(f"{f.name}: a return has income of 0, so its surplus margin is undefined; leave it out or check it")

    if df.duplicated(["charity_number", "year_end"]).any():
        raise RealDataError(f"{f.name}: duplicate (charity_number, year_end) rows")
    bad_status = set(df["check_status"]) - CHECK_VALUES
    if bad_status:
        raise RealDataError(f"{f.name}: check_status must be one of {sorted(CHECK_VALUES)}, found {sorted(bad_status)}")

    dim = df[DIM_COLS].drop_duplicates()
    if dim["charity_number"].duplicated().any():
        raise RealDataError(f"{f.name}: a charity has more than one name, region, type or URL across its rows")

    fact = df[FACT_COLS].copy()
    fact["year_end"] = fact["year_end"].dt.strftime("%Y-%m-%d")
    fact["data_origin"] = "real"
    dim = dim.assign(data_origin="real").reset_index(drop=True)
    return dim, fact.sort_values(["charity_number", "year_end"]).reset_index(drop=True)


def load_population(path: Path | None = None) -> pd.DataFrame | None:
    """Stats NZ estimated resident population at 30 June, by region, age group and sex. None if the file is absent.

    The file is the figure.nz export of Stats NZ's "Subnational population estimates (RC, SA2), by age and sex, at 30 June
    1996-2025 (2025 boundaries)". It does NOT hold every year: only 1996, 2001, 2006, 2013, 2018, 2023, 2024 and 2025.
    Of the Active NZ survey years (2017-2019, 2021-2023) only 2018 and 2023 have a matching population year. 2025 is provisional.
    """
    f = Path(path) if path else POPULATION_FILE
    if not f.exists():
        return None
    raw = pd.read_csv(f, encoding="utf-8-sig", dtype={"Region Code": str})     # the file starts with a byte-order mark
    need = ["Year as at 30 June", "Age group", "Sex", "Region", "Region Code", "Value", "Value Unit"]
    missing = [c for c in need if c not in raw.columns]
    if missing:
        raise RealDataError(f"{f.name}: missing columns {missing}")
    if raw.empty:
        raise RealDataError(f"{f.name}: no rows")
    v = pd.to_numeric(raw["Value"], errors="coerce")
    if v.isna().any() or (v < 0).any():
        raise RealDataError(f"{f.name}: Value has blank, non-numeric or negative entries")
    if set(raw["Value Unit"].str.lower().unique()) != {"number"}:
        raise RealDataError(f"{f.name}: expected Value Unit = Number, found {sorted(raw['Value Unit'].unique())}")
    out = pd.DataFrame({"year": raw["Year as at 30 June"].astype(int), "region": raw["Region"], "region_code": raw["Region Code"],
                        "age_group": raw["Age group"], "sex": raw["Sex"], "population": v.round().astype(int)})
    if out.duplicated(["year", "region", "age_group", "sex"]).any():
        raise RealDataError(f"{f.name}: duplicate (year, region, age_group, sex) rows")
    if not {"Male", "Female", "Total"} >= set(out["sex"]):
        raise RealDataError(f"{f.name}: unexpected Sex values {sorted(set(out['sex']))}")
    out["is_provisional"] = (out["year"] == out["year"].max()).astype(int)       # Stats NZ marks the latest year as provisional
    out["data_origin"] = "real"
    return out[POPULATION_COLS + ["data_origin"]]


def unchecked_summary(fact: pd.DataFrame) -> tuple[int, int]:
    """(rows not yet checked against the live register, total rows)."""
    return int((fact["check_status"] == "not_checked").sum()), len(fact)


if __name__ == "__main__":
    out = load_charity_returns()
    if out is None:
        raise SystemExit(f"{CHARITY_FILE.relative_to(ROOT)} not found")
    d, fct = out
    n_un, n = unchecked_summary(fct)
    print(f"OK: {len(d)} charities, {n} annual returns ({n_un} not yet checked against the live register)")
