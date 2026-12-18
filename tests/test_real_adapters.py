"""Tests for the real-data layer (Charities Register returns). Real data stays apart from synthetic data."""
import sqlite3
from datetime import date

import pandas as pd
import pytest

import build_db
import real_adapters
import run_queries
from real_adapters import RealDataError, load_charity_returns

GOOD = {
    "charity_number": "CC00001", "charity_name": "Example Basketball Association", "region": "Wellington",
    "entity_type": "Incorporated society", "year_end": "2024-12-31", "total_income_nzd": 1000, "total_expenditure_nzd": 900,
    "register_url": "https://register.charities.govt.nz/Charity/CC00001", "retrieved_on": "2026-12-12", "check_status": "not_checked",
}


def _write(tmp_path, rows):
    f = tmp_path / "charities.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    return f


def test_missing_file_returns_none(tmp_path):
    assert load_charity_returns(tmp_path / "nope.csv") is None


def test_valid_file_loads_and_is_labelled_real(tmp_path):
    f = _write(tmp_path, [GOOD, {**GOOD, "year_end": "2023-12-31"}])
    dim, fact = load_charity_returns(f, today=date(2026, 12, 12))
    assert len(dim) == 1 and len(fact) == 2
    assert set(dim["data_origin"]) == {"real"} and set(fact["data_origin"]) == {"real"}


@pytest.mark.parametrize("change, message", [
    ({"year_end": "2099-12-31"}, "future"),
    ({"total_income_nzd": -5}, "negative"),
    ({"total_income_nzd": 0}, "income of 0"),
    ({"total_expenditure_nzd": None}, "blank or non-numeric"),
    ({"check_status": "maybe"}, "check_status"),
    ({"year_end": "not a date"}, "unparseable"),
])
def test_bad_rows_fail_loudly(tmp_path, change, message):
    f = _write(tmp_path, [{**GOOD, **change}])
    with pytest.raises(RealDataError, match=message):
        load_charity_returns(f, today=date(2026, 12, 12))


def test_duplicate_return_and_inconsistent_charity_fail(tmp_path):
    with pytest.raises(RealDataError, match="duplicate"):
        load_charity_returns(_write(tmp_path, [GOOD, GOOD]), today=date(2026, 12, 12))
    with pytest.raises(RealDataError, match="more than one"):
        load_charity_returns(_write(tmp_path, [GOOD, {**GOOD, "year_end": "2023-12-31", "region": "Otago"}]), today=date(2026, 12, 12))


# ------------------------------------------------ the shipped file and the database
@pytest.fixture(scope="module")
def real_db():
    if not real_adapters.CHARITY_FILE.exists():
        pytest.skip("no real charity file")
    build_db.main()
    con = sqlite3.connect(build_db.DB)
    yield con
    con.close()


def test_shipped_file_is_valid_and_has_enough_associations():
    dim, fact = load_charity_returns()
    assert len(dim) >= 8
    assert fact.groupby("charity_number").size().min() >= 5   # q23 uses each charity's last five returns


def test_real_tables_are_all_real_and_separate(real_db):
    for t in ["dim_real_charity", "fact_real_charity_return"]:
        assert real_db.execute(f"SELECT COUNT(*) FROM {t} WHERE data_origin <> 'real'").fetchone()[0] == 0
    # no foreign key links the real tables to any synthetic table
    for t in ["dim_real_charity", "fact_real_charity_return"]:
        targets = {r[2] for r in real_db.execute(f"PRAGMA foreign_key_list({t})")}
        assert targets <= {"dim_real_charity"}


def test_q23_matches_an_independent_pandas_calculation(real_db):
    q = run_queries.run_all()["q23_real_association_finance_summary"].set_index("charity_name")
    _, fact = load_charity_returns()
    name = pd.read_sql("SELECT charity_number, charity_name FROM dim_real_charity", real_db).set_index("charity_number")["charity_name"]
    for num, g in fact.groupby("charity_number"):
        last5 = g.sort_values("year_end", ascending=False).head(5)
        surplus = last5["total_income_nzd"] - last5["total_expenditure_nzd"]
        row = q.loc[name[num]]
        assert row["returns_used"] == len(last5)
        assert row["pooled_margin_last5_pct"] == pytest.approx(round(100 * surplus.sum() / last5["total_income_nzd"].sum(), 1), abs=0.051)
        assert row["deficit_years_in_last5"] == int((surplus < 0).sum())
        assert row["latest_year_end"] == last5["year_end"].iloc[0]


def test_headline_duplicate_detection_is_recorded_in_a_report(real_db):
    r = pd.read_csv(build_db.REPORTS / "dq_duplicate_detection_overall.csv").iloc[0]
    assert r.recall >= 0.98 and r.precision >= 0.98
    assert r.true_positives <= min(r.injected_copies, r.flagged)
