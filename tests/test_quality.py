"""Tests for the cleaning rules and for the built database.

Unit tests check the helpers. Pipeline tests check the rules against the
ground-truth defect log the generator wrote (the rules never see that log).
"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import build_db
import quality
import run_queries

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "data" / "raw" / "synthetic"


# ---------------------------------------------------------------- unit tests
def test_norm_text_strips_macrons_and_punctuation():
    assert quality.norm_text("  Tāwhiri-Smith ") == "tawhiri smith"
    assert quality.norm_text(None) == ""


@pytest.mark.parametrize("raw,expected", [
    ("AKL", "Auckland"), ("auckland ", "Auckland"), ("Tāmaki Makaurau", "Auckland"),
    ("Manawatu-Wanganui", "Manawatū-Whanganui"), ("Wellington Region", "Wellington"),
    ("HAWKES BAY", "Hawke's Bay"), ("Narnia", None), ("", None),
])
def test_region_mapping(raw, expected):
    assert quality.norm_region(raw) == expected


def test_parse_dob_variants():
    assert quality.parse_dob("2010-06-06")[1] == "ok"
    d, status = quality.parse_dob("21/03/2016")
    assert status == "dmy" and (d.year, d.month, d.day) == (2016, 3, 21)
    assert quality.parse_dob("")[1] == "missing"
    assert quality.parse_dob("31/02/2016")[1] == "invalid"
    assert quality.parse_dob("not a date")[1] == "invalid"


def test_email_validation():
    assert quality.valid_email("a.b12@example.org")
    for bad in ["", "a.b12example.org", "a@@example.org", "a@example", None]:
        assert not quality.valid_email(bad)


def test_age_band_edges():
    assert quality.age_band(4) == "Under 5" and quality.age_band(5) == "5-8"
    assert quality.age_band(18) == "16-18" and quality.age_band(19) == "19-34"
    assert quality.age_band(None) == "Unknown"


def test_exact_duplicate_is_excluded_and_original_kept():
    assoc = pd.DataFrame({"association_code": ["A1"], "region": ["Auckland"]})
    prog = pd.DataFrame({"programme_id": [3], "programme_name": ["Secondary School"], "min_age": [13],
                         "max_age": [18], "standard_fee_nzd": [120.0]})
    row = dict(association_code="A1", season=2025, programme="Secondary School", first_name="Mia", last_name="Reid",
               dob="2010-05-05", gender="Female", region_text="Auckland", email="mia.reid1@example.org",
               consent_marketing="Y", registration_date="2025-03-01", fee_paid="120.0", status="Active")
    raw = pd.DataFrame([{**row, "registration_id": "R000001"}, {**row, "registration_id": "R000002"}])
    clean, issues, _ = quality.run_quality(raw, assoc, prog)
    flagged = clean.set_index("registration_id")["is_duplicate"]
    assert flagged["R000001"] == 0 and flagged["R000002"] == 1
    assert set(issues.loc[issues.registration_id == "R000002", "rule_id"]) == {"DQ01"}
    assert clean.loc[clean.registration_id == "R000002", "person_key"].isna().all()


# ------------------------------------------------------- pipeline / database
@pytest.fixture(scope="session")
def db():
    if not (SYN / "registrations_export_raw.csv").exists():
        pytest.skip("synthetic data not generated; run src/generate_synthetic.py")
    build_db.main()
    con = sqlite3.connect(build_db.DB)
    yield con
    con.close()


def test_rules_against_ground_truth(db):
    ev = pd.read_csv(ROOT / "reports" / "dq_rule_validation.csv").set_index("rule_id")
    # field-level rules are simple conditions: expect (near) perfect agreement
    for rule in ["DQ04", "DQ05", "DQ06", "DQ07", "DQ08", "DQ09", "DQ10", "DQ11", "DQ12", "DQ13", "DQ14"]:
        assert ev.loc[rule, "recall"] >= 0.99 and ev.loc[rule, "precision"] >= 0.99, rule


def test_duplicate_detection_overall(db):
    iss = pd.read_csv(ROOT / "reports" / "dq_issues_detail.csv")
    truth = pd.read_csv(SYN / "_validation" / "defect_log_groundtruth.csv")
    t = set(truth.loc[truth.defect_type.str.startswith("DUP"), "registration_id"])
    f = set(iss.loc[iss.rule_id.isin(["DQ01", "DQ02", "DQ03"]), "registration_id"])
    recall, precision = len(t & f) / len(t), len(t & f) / len(f)
    assert recall >= 0.98 and precision >= 0.98, (recall, precision)


def test_analytic_table_has_no_personal_identifiers(db):
    cols = {r[1] for r in db.execute("PRAGMA table_info(fact_registration)")}
    assert not cols & {"first_name", "last_name", "dob", "email", "date_of_birth"}


def test_duplicates_have_no_person_key_and_counts_reconcile(db):
    assert db.execute("SELECT COUNT(*) FROM fact_registration WHERE is_duplicate=1 AND person_key IS NOT NULL").fetchone()[0] == 0
    for season, raw_n, uniq, dup, _ in db.execute("SELECT * FROM (SELECT season, COUNT(*), SUM(is_duplicate=0), SUM(is_duplicate), 0 FROM fact_registration GROUP BY season)"):
        assert uniq + dup == raw_n


def test_every_fact_row_is_labelled_with_data_origin(db):
    for t in ["fact_registration", "fact_campaign_week", "fact_web_daily", "fact_ticket_sales", "fact_survey", "fact_finance_month"]:
        assert db.execute(f"SELECT COUNT(*) FROM {t} WHERE data_origin IS NULL OR data_origin = ''").fetchone()[0] == 0, t


def test_all_queries_run_and_ticketing_reconciles(db):
    res = run_queries.run_all()
    assert len(res) >= 20 and all(len(df) > 0 for df in res.values())
    assert (res["q20_ticketing_reconciliation"]["difference"].abs() < 0.01).all()
    assert res["q01_registrations_by_season"]["unique_registrations"].is_monotonic_increasing


def test_person_season_table_matches_retention_query(db):
    res = run_queries.run_all()
    ps = res["q22_person_season_retention_flags"]
    by_season = ps.groupby("season")["returned_next_season"].mean().mul(100).round(1)
    q4 = res["q04_retention_by_season"].set_index("season")["retention_pct"]
    assert (by_season - q4).abs().max() < 0.06


def test_contactable_flag_consistent_with_rules(db):
    n = db.execute("""SELECT COUNT(*) FROM fact_registration r WHERE r.contactable = 1 AND
        (r.marketing_consent <> 'Y' OR r.is_duplicate = 1 OR EXISTS
         (SELECT 1 FROM dq_issue i WHERE i.registration_id = r.registration_id AND i.rule_id = 'DQ10'))""").fetchone()[0]
    assert n == 0
