"""Build db/insights.sqlite from raw files: clean, validate, load.

Pipeline:  raw CSV -> quality rules -> cleaned tables + issue log -> SQLite -> reports
Run:       python src/build_db.py
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from quality import RULES, evaluate_against_truth, run_quality
from real_adapters import load_charity_returns, load_population, unchecked_summary
from real_active_nz import load_extracts

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "data" / "raw" / "synthetic"
REAL = ROOT / "data" / "raw" / "real"
DB = ROOT / "db" / "insights.sqlite"
REPORTS = ROOT / "reports"


def load_optional_real_campaigns() -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """If you add data/raw/real/campaign_weekly_real.csv (see the TEMPLATE file) it is loaded with data_origin='real'."""
    f = REAL / "campaign_weekly_real.csv"
    if not f.exists():
        return None
    r = pd.read_csv(f)
    camp_cols = ["campaign_id", "campaign_name", "channel", "audience", "objective", "start_date", "end_date"]
    week_cols = ["campaign_id", "week_start", "impressions", "clicks", "conversions", "spend_nzd"]
    camps = r[camp_cols].drop_duplicates("campaign_id").assign(data_origin="real")
    weeks = r[week_cols].assign(data_origin="real")
    return camps, weeks


def main() -> None:
    DB.parent.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    if DB.exists():
        DB.unlink()

    assoc = pd.read_csv(SYN / "dim_association.csv")
    prog = pd.read_csv(SYN / "dim_programme.csv")
    raw = pd.read_csv(SYN / "registrations_export_raw.csv", dtype=str, keep_default_na=False)
    raw["season"] = raw["season"].astype(int)

    clean, issues, stats = run_quality(raw, assoc, prog)
    truth_path = SYN / "_validation" / "defect_log_groundtruth.csv"
    evaluation = evaluate_against_truth(issues, pd.read_csv(truth_path)) if truth_path.exists() else None

    overall = None
    if truth_path.exists():
        truth = pd.read_csv(truth_path)
        injected = set(truth.loc[truth["defect_type"].str.startswith("DUP"), "registration_id"])
        flagged = set(issues.loc[issues["rule_id"].isin(["DQ01", "DQ02", "DQ03"]), "registration_id"])
        tp = len(injected & flagged)
        overall = pd.DataFrame([{"scope": "duplicate rules DQ01-DQ03 combined", "injected_copies": len(injected), "flagged": len(flagged),
                                 "true_positives": tp, "recall": tp / len(injected), "precision": tp / len(flagged)}])

    con = sqlite3.connect(DB)
    con.executescript((ROOT / "sql" / "schema.sql").read_text())
    assoc.to_sql("dim_association", con, if_exists="append", index=False)
    prog.to_sql("dim_programme", con, if_exists="append", index=False)
    clean.to_sql("fact_registration", con, if_exists="append", index=False)
    RULES.assign(auto_fixable=RULES["auto_fixable"].astype(int)).to_sql("dim_dq_rule", con, if_exists="append", index=False)
    issues.to_sql("dq_issue", con, if_exists="append", index=False)

    camps = pd.read_csv(SYN / "campaigns.csv")
    weeks = pd.read_csv(SYN / "campaign_weekly.csv")
    real = load_optional_real_campaigns()
    if real:
        camps = pd.concat([camps, real[0]], ignore_index=True)
        weeks = pd.concat([weeks, real[1]], ignore_index=True)
    camps.to_sql("dim_campaign", con, if_exists="append", index=False)
    weeks.to_sql("fact_campaign_week", con, if_exists="append", index=False)
    pd.read_csv(SYN / "web_daily.csv").to_sql("fact_web_daily", con, if_exists="append", index=False)
    pd.read_csv(SYN / "events.csv").to_sql("dim_event", con, if_exists="append", index=False)
    pd.read_csv(SYN / "ticket_sales.csv").to_sql("fact_ticket_sales", con, if_exists="append", index=False)
    pd.read_csv(SYN / "fan_survey.csv").to_sql("fact_survey", con, if_exists="append", index=False)
    pd.read_csv(SYN / "dim_finance_category.csv").to_sql("dim_finance_category", con, if_exists="append", index=False)
    pd.read_csv(SYN / "finance_monthly.csv").to_sql("fact_finance_month", con, if_exists="append", index=False)
    real_fin = load_charity_returns()
    real_pop = load_population()
    if real_pop is not None:
        real_pop.to_sql("fact_real_population", con, if_exists="append", index=False)
    real_anz = load_extracts()
    if real_anz is not None:
        real_anz[0].assign(data_origin="real").to_sql("fact_real_active_nz_rate", con, if_exists="append", index=False)
        real_anz[1].assign(data_origin="real").to_sql("fact_real_active_nz_profile", con, if_exists="append", index=False)
    if real_fin:
        real_fin[0].to_sql("dim_real_charity", con, if_exists="append", index=False)
        real_fin[1].to_sql("fact_real_charity_return", con, if_exists="append", index=False)
    con.commit()

    # integrity checks (fail loudly rather than ship a broken database)
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    assert not fk, f"foreign key violations: {fk[:5]}"
    n_reg = con.execute("SELECT COUNT(*) FROM fact_registration").fetchone()[0]
    assert n_reg == stats["n_raw"], "row count changed during load"
    con.close()

    issues.to_csv(REPORTS / "dq_issues_detail.csv", index=False)
    if evaluation is not None:
        evaluation.to_csv(REPORTS / "dq_rule_validation.csv", index=False)
    print(f"Loaded {n_reg:,} registrations ({stats['n_duplicates']:,} flagged surplus duplicates), {len(issues):,} issues -> {DB.relative_to(ROOT)}")
    if evaluation is not None:
        print(evaluation.round(3).to_string(index=False))
    if overall is not None:
        overall.to_csv(REPORTS / "dq_duplicate_detection_overall.csv", index=False)
        o = overall.iloc[0]
        print(f"Duplicate detection overall: recall {o.recall:.1%}, precision {o.precision:.1%} ({o.true_positives} of {o.injected_copies} injected copies; {o.flagged} flagged)")
    if real_pop is not None and real_anz is not None:
        print(f"[REAL] Stats NZ population: {len(real_pop):,} rows ({real_pop['year'].nunique()} years); "
              f"Active NZ 2023: {len(real_anz[0])} rate rows, {len(real_anz[1])} basketball-player profile rows")
    if real_fin:
        n_un, n_rows = unchecked_summary(real_fin[1])
        print(f"[REAL] Charities Register: {len(real_fin[0])} charities, {n_rows} annual returns loaded; {n_un} not yet checked against the live register")


if __name__ == "__main__":
    main()
