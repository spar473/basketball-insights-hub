"""Extract basketball figures from Sport NZ's Active NZ 2023 "Sports and Activities" tables (REAL data).

Input  (not committed; .gitignore excludes *.xlsx):
    data/raw/real/active_nz_2023_sports_activities.xlsx
        = https://sportnz.org.nz/media/su2m0iqt/sports-and-activities-tables-active-nz-2023-final.xlsx
Output (small, committed, every row traceable to a workbook cell):
    data/raw/real/active_nz_rates_extract.csv     participation rates for basketball and 9 other team ball sports
    data/raw/real/active_nz_profile_extract.csv   who the basketball players are: gender, age and Regional Sports Trust

Run:  python src/real_active_nz.py            (re-extract from the workbook)

What the two kinds of table mean (checked against the workbook, not assumed):
  * RATES come from the Participation sheets, "all activities" tables: the share of ALL respondents who did the
    activity. Young people (5-17): in the last 7 days. Adults (18+): in the last 12 months. Not comparable with each
    other, so never put them on one axis.
  * PROFILE comes from the "Last 7 days" sheets, basketball column: the make-up of the people who played basketball
    (for example 75% male). It is NOT a participation rate by gender or region; the workbook has no all-respondents
    column to turn it into one.
  * Survey results: rounded, with sampling error. Bases under 100 are small and under 30 very small (Sport NZ's wording).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "raw" / "real"
XLSX = REAL / "active_nz_2023_sports_activities.xlsx"
RATES_CSV = REAL / "active_nz_rates_extract.csv"
PROFILE_CSV = REAL / "active_nz_profile_extract.csv"

YEARS = [2017, 2018, 2019, 2021, 2022, 2023]          # no 2020 survey (lockdown gap), per the workbook notes
YP, AD = "young_people_5_17", "adults_18_plus"

# Team ball sports available in BOTH populations, so a rank among them is like-for-like. Our choice, stated openly.
TEAM_SPORTS = {
    YP: {"Football/Soccer": "Football/Soccer", "Basketball or Mini-ball": "Basketball", "Netball": "Netball",
         "Rugby or Rippa Rugby": "Rugby", "Touch": "Touch", "Rugby league": "Rugby league", "Cricket": "Cricket",
         "Hockey or floorball": "Hockey", "Volleyball or Kiwi Volley": "Volleyball", "Softball or T-ball": "Softball"},
    AD: {"Football (soccer)": "Football/Soccer", "Basketball": "Basketball", "Netball": "Netball", "Rugby": "Rugby",
         "Touch rugby": "Touch", "Rugby league": "Rugby league", "Cricket": "Cricket", "Hockey": "Hockey",
         "Volleyball": "Volleyball", "Softball": "Softball"},
}
# (population, sheet, heading of the all-respondents table, label of its base row, period, cross-check against basketball's own group?)
RATE_SPECS = [
    (YP, "YoungPeople_Participation", "ALL ACTIVITIES DONE OVER THE LAST 7 DAYS - ALL RESPONDENTS", "Unweighted Base", "last_7_days", True),
    (AD, "Adults_Participation", "ACTIVITIES DONE OVER THE LAST 12 MONTHS - ALL RESPONDENTS", "Total (Unweighted)", "last_12_months", True),
    # Adults also have a last-7-days table, which is the like-for-like comparison with young people (same period).
    (AD, "Adults_Participation", "WEEKLY PARTICIPATION IN EACH SPORT OR ACTIVITY", "Total (Unweighted)", "last_7_days", False),
]
GROUP_CHECK = {  # basketball's own column group in the same sheet; its "Yes" row must equal the all-activities figure
    YP: "Basketball or Mini ball", AD: "Basketball",
}
PROFILE_SHEETS = {YP: "YoungPeople_Last 7 days", AD: "Adults_Last 7 days"}
PROFILE_BLOCKS = {"REGIONAL SPORTING TRUST (RST)": "region_rst", "AGE": "age", "GENDER": "gender"}

RATE_COLS = ["population_group", "period", "activity", "year", "rate", "unweighted_base", "ci95_low", "ci95_high",
             "is_team_ball_sport", "source_sheet", "source_cell"]
PROFILE_COLS = ["population_group", "dimension", "category", "is_rollup", "year", "share", "unweighted_base", "base_note",
                "source_sheet", "source_cell"]


class ActiveNZError(ValueError):
    """The workbook is not laid out as this parser expects. Fail loudly rather than extract the wrong cells."""


def col_letter(idx0: int) -> str:
    n, s = idx0 + 1, ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def cell(sheet: str, row0: int, col0: int) -> str:
    return f"{sheet}!{col_letter(col0)}{row0 + 1}"


def num(v):
    """Workbook value to float, or None for '-', '*' and blanks (not asked, or too few answers)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return None


def wald_ci(p: float | None, n: float | None) -> tuple[float | None, float | None]:
    """Approximate 95% interval for a survey proportion using the UNWEIGHTED base (simple random sampling).
    Survey weights make the true interval wider, so treat this as a floor on the uncertainty."""
    if p is None or not n or n <= 0:
        return None, None
    half = 1.96 * math.sqrt(p * (1 - p) / n)
    return round(max(0.0, p - half), 4), round(min(1.0, p + half), 4)


# Roll-up rows add up other rows of the same block, so they must never be summed with them. NET rows say so; the Auckland
# combined row and the young-people Tamariki/Rangatahi age groups do not, so they are named here and the tests
# check that each equals the rows it combines.
ROLLUP_LABELS = {"Aktive", "Auckland combined",                                   # the four Auckland trusts combined
                 "Tamariki: 5 to 11 years", "Rangatahi: 12 to 17 years"}        # 5-7 + 8-11, and 12-14 + 15-17


def is_rollup(label: str) -> bool:
    return label.upper().startswith("NET") or label in ROLLUP_LABELS


def base_note(n: float | None) -> str:
    if n is None:
        return "no base"
    return "very small (<30)" if n < 30 else "small (<100)" if n < 100 else ""


def read_sheets(path: Path, names: list[str]) -> dict[str, list[list]]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    missing = [n for n in names if n not in wb.sheetnames]
    if missing:
        raise ActiveNZError(f"workbook is missing sheets {missing}")
    return {n: [list(r) for r in wb[n].iter_rows(values_only=True)] for n in names}


def find_row(rows, text, start=0, col=0, exact=True):
    for i in range(start, len(rows)):
        v = rows[i][col] if col < len(rows[i]) else None
        if isinstance(v, str) and ((v.strip() == text) if exact else (text in v)):
            return i
    raise ActiveNZError(f"row labelled {text!r} not found from row {start + 1}")


def find_table_base(rows, heading, base_label, within=12) -> int:
    """Row of the base line of the table titled `heading`. Some titles also appear earlier in a sheet (contents blocks,
    other tables), so accept only an occurrence whose base row follows within a few rows, and require exactly one."""
    hits = []
    for i, r in enumerate(rows):
        if isinstance(r[0], str) and r[0].strip() == heading:
            for j in range(i + 1, min(i + within, len(rows))):
                if isinstance(rows[j][0], str) and rows[j][0].strip() == base_label and isinstance(rows[j][1], (int, float)):
                    hits.append(j)
                    break
    if len(hits) != 1:
        raise ActiveNZError(f"table {heading!r} with base row {base_label!r}: found {len(hits)} candidates (expected 1)")
    return hits[0]


def header_years(rows, group_col, row_idx=4) -> list[int]:
    """Check the six year headers (2017-2023, no 2020) of a column group; row 5 of the sheet unless told otherwise."""
    try:
        ys = [int(rows[row_idx][group_col + k]) for k in range(6)]
    except (TypeError, ValueError):
        ys = []
    if ys != YEARS:
        raise ActiveNZError(f"expected survey years {YEARS} at row {row_idx + 1}, found {ys}")
    return ys


def extract_rates(data: dict[str, list[list]]) -> pd.DataFrame:
    out = []
    for pop, sheet, heading, base_label, period, check in RATE_SPECS:
        rows = data[sheet]
        b = find_table_base(rows, heading, base_label)
        header_years(rows, 1, row_idx=b - 1)               # years sit on the row just above the base row
        bases = [num(rows[b][1 + k]) for k in range(6)]
        end = next((i for i in range(b + 1, len(rows)) if isinstance(rows[i][0], str) and rows[i][0].startswith("Base:")), len(rows))
        first = len(out)
        for label, canon in TEAM_SPORTS[pop].items():
            hits = [i for i in range(b + 1, end) if isinstance(rows[i][0], str) and rows[i][0].strip() == label]
            if len(hits) != 1:
                raise ActiveNZError(f"{sheet} / {period}: {label!r} found {len(hits)} times in its table (expected 1)")
            i = hits[0]
            for k, y in enumerate(YEARS):
                p = num(rows[i][1 + k])
                lo, hi = wald_ci(p, bases[k])
                out.append(dict(population_group=pop, period=period, activity=canon, year=y, rate=p, unweighted_base=bases[k],
                                ci95_low=lo, ci95_high=hi, is_team_ball_sport=1, source_sheet=sheet, source_cell=cell(sheet, i, 1 + k)))
        if check:  # integrity: the table figure must equal basketball's own "Yes" row in the same sheet
            gcol = next(j for j, v in enumerate(rows[3]) if isinstance(v, str) and v.strip() == GROUP_CHECK[pop])
            header_years(rows, gcol)
            yes = find_row(rows, "Yes", start=8)
            for k, y in enumerate(YEARS):
                a_ = num(rows[yes][gcol + k])
                t = next(r for r in out[first:] if r["activity"] == "Basketball" and r["year"] == y)["rate"]
                if a_ is None or t is None or abs(a_ - t) > 1e-9:
                    raise ActiveNZError(f"{sheet}: basketball {y} is {t} in the all-activities table but {a_} in its own group")
    return pd.DataFrame(out, columns=RATE_COLS)


def extract_profile(data: dict[str, list[list]]) -> pd.DataFrame:
    out = []
    for pop, sheet in PROFILE_SHEETS.items():
        rows = data[sheet]
        gcol = next(j for j, v in enumerate(rows[3]) if isinstance(v, str) and "basketball" in v.lower())
        header_years(rows, gcol)
        for heading, dim in PROFILE_BLOCKS.items():
            h = find_row(rows, heading)
            ub = find_row(rows, "Unweighted Base", start=h)
            bases = [num(rows[ub][gcol + k]) for k in range(6)]
            i = find_row(rows, "Base", start=ub) + 1
            while i < len(rows) and isinstance(rows[i][0], str) and rows[i][0].strip():
                label = rows[i][0].strip()
                for k, y in enumerate(YEARS):
                    out.append(dict(population_group=pop, dimension=dim, category=label, is_rollup=int(is_rollup(label)),
                                    year=y, share=num(rows[i][gcol + k]), unweighted_base=bases[k], base_note=base_note(bases[k]),
                                    source_sheet=sheet, source_cell=cell(sheet, i, gcol + k)))
                i += 1
    return pd.DataFrame(out, columns=PROFILE_COLS)


def extract(path: Path = XLSX) -> tuple[pd.DataFrame, pd.DataFrame]:
    names = sorted({sp[1] for sp in RATE_SPECS} | set(PROFILE_SHEETS.values()))
    data = read_sheets(path, names)
    return extract_rates(data), extract_profile(data)


def load_extracts() -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """The committed extract CSVs (no workbook needed). None if they have not been created yet."""
    if not (RATES_CSV.exists() and PROFILE_CSV.exists()):
        return None
    rates, profile = pd.read_csv(RATES_CSV), pd.read_csv(PROFILE_CSV)
    for df, cols, name in [(rates, RATE_COLS, RATES_CSV.name), (profile, PROFILE_COLS, PROFILE_CSV.name)]:
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise ActiveNZError(f"{name}: missing columns {missing}")
    for df, col, name in [(rates, "rate", "rates"), (profile, "share", "profile")]:
        v = df[col].dropna()
        if ((v < 0) | (v > 1)).any():
            raise ActiveNZError(f"{name}: {col} outside 0-1")
    if rates.duplicated(["population_group", "period", "activity", "year"]).any():
        raise ActiveNZError("rates: duplicate (population_group, period, activity, year)")
    if profile.duplicated(["population_group", "dimension", "category", "year"]).any():
        raise ActiveNZError("profile: duplicate rows")
    return rates, profile


def main() -> None:
    if not XLSX.exists():
        sys.exit(f"{XLSX.relative_to(ROOT)} not found. Download the Sports and Activities tables from Sport NZ and save it there.")
    rates, profile = extract()
    rates.to_csv(RATES_CSV, index=False)
    profile.to_csv(PROFILE_CSV, index=False)
    b = rates[(rates.activity == "Basketball") & (rates.year == 2023)].set_index(["population_group", "period"])["rate"]
    print(f"Wrote {len(rates)} rate rows and {len(profile)} profile rows. Basketball 2023: young people {b[(YP, 'last_7_days')]:.1%} "
          f"(last 7 days), adults {b[(AD, 'last_12_months')]:.1%} (last 12 months), {b[(AD, 'last_7_days')]:.1%} (last 7 days)")


if __name__ == "__main__":
    main()
