"""Generate docs/data_dictionary.md from the live SQLite schema.

Every column must have a description below: the script fails if a new column is added
without one, so the dictionary cannot silently go stale.
Run: python src/make_data_dictionary.py
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "insights.sqlite"

TABLE_NOTES = {
    "dim_association": "Association lookup. Synthetic codes and names; regions are real NZ regions.",
    "dim_programme": "Programme lookup with eligible age range and standard fee (used by validation rules DQ07 and DQ14).",
    "fact_registration": "One row per registration record after cleaning. Duplicates are KEPT but flagged (is_duplicate = 1) so reports can show raw versus unique counts. Holds no names, emails or dates of birth.",
    "dim_dq_rule": "The 14 data-quality rules: what each checks, how severe it is, and whether the fix is automatic.",
    "dq_issue": "One row per record per rule broken. A record can appear several times.",
    "dim_campaign": "Campaign attributes. Synthetic unless data_origin = 'real'.",
    "fact_campaign_week": "Weekly campaign results: impressions, clicks, attributed registrations and spend.",
    "fact_web_daily": "GA4-style daily web export by channel group and device. Not reconciled to registrations by design.",
    "dim_event": "Events with capacity (ticketing).",
    "fact_ticket_sales": "Ticket lines by event, ticket type and sales channel.",
    "fact_survey": "Fan survey responses (voice-of-the-fan style). One row per respondent; no identifying fields.",
    "dim_finance_category": "Chart of revenue and expense categories (simplified).",
    "fact_finance_month": "Monthly budget and actual by category, calendar 2025, NZD.",
    "dim_real_charity": "REAL DATA. Regional basketball charities whose annual returns were read from the public Charities Register. Not linked to any synthetic table.",
    "fact_real_charity_return": "REAL DATA. One row per annual return: total income and total expenditure, NZD, as shown on the Charities Register page. Unfiled years are left out.",
    "fact_real_active_nz_rate": "REAL DATA. Sport NZ Active NZ survey: share of ALL respondents who did basketball or one of nine other team ball sports, by survey year 2017-2023 (no 2020). Young people 5-17: last 7 days. Adults 18+: last 12 months and last 7 days. Every row cites its workbook cell. Survey estimates, rounded to 0.1 point.",
    "fact_real_active_nz_profile": "REAL DATA. Active NZ survey: who the people who played basketball are (share of PLAYERS by gender, age group and Regional Sports Trust). A profile, not a participation rate. Roll-up rows are flagged and must not be summed with their parts.",
    "fact_real_population": "REAL DATA. Stats NZ estimated resident population at 30 June by region, age group and sex. Only 1996, 2001, 2006, 2013, 2018, 2023, 2024 and 2025 are in the file; 2025 is provisional. Aggregate age groups (0-14, 15-39, 40-64, 65-*, total) sit alongside the five-year bands: never add them together.",
}

COLS = {
    "association_code": "Association identifier (synthetic, ASSOC-nn).", "association_name": "Display name (synthetic).",
    "region": "NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island.",
    "programme_id": "Programme identifier.", "programme_name": "Programme name.", "min_age": "Youngest eligible age at season.",
    "max_age": "Oldest eligible age at season.", "standard_fee_nzd": "Standard programme fee in NZD.",
    "registration_id": "Unique id of the registration record in the export.", "season": "Season (calendar year).",
    "person_key": "Salted-hash pseudonymous key from name + date of birth. NULL if DOB unusable or the row is a surplus duplicate.",
    "age_at_season": "Season year minus birth year. NULL where DOB is missing, impossible or fails the programme age check.",
    "age_band": "Age band derived from age_at_season ('Unknown' when not usable).", "gender": "Standardised gender value.",
    "registration_date": "Date the registration was made (text, ISO).", "fee_paid_nzd": "Fee recorded as paid, NZD.",
    "status": "Registration status: Active, Withdrawn or Pending.",
    "marketing_consent": "Y / N / Unknown (blank in source is treated as Unknown, i.e. no consent).",
    "is_duplicate": "1 if this row is a surplus duplicate of an earlier registration (excluded from unique counts).",
    "contactable": "1 if consent = Y, email valid and not a surplus duplicate: the audience a CRM campaign could reach.",
    "include_in_age_analysis": "1 if DOB is valid and consistent with the programme age range.",
    "charity_number": "Charities Register number (CCnnnnn).", "charity_name": "Registered charity name.",
    "entity_type": "Incorporated society or Limited company.", "register_url": "Public Charities Register page the figures were read from.",
    "year_end": "Balance date the annual return covers, YYYY-MM-DD.", "total_income_nzd": "Total income (gross income) on the annual return, NZD.",
    "total_expenditure_nzd": "Total expenditure on the annual return, NZD.", "retrieved_on": "Date of the register page copy the figures were read from.",
    "population_group": "young_people_5_17 or adults_18_plus (Active NZ survey populations).",
    "period": "Time window the survey question asked about: last_7_days or last_12_months.",
    "activity": "Sport or activity name, standardised across the young-people and adult tables (e.g. Basketball covers 'Basketball or Mini-ball' for young people).",
    "year": "Calendar year: survey year (2017-2023, no 2020) in the Active NZ tables; 30 June reference year in the Stats NZ population table.",
    "rate": "Share of ALL respondents (0 to 1) who did the activity in the period. NULL where the workbook shows '-' or '*' (not asked or too few answers).",
    "unweighted_base": "Number of survey respondents behind the figure (unweighted). Under 100 is small and under 30 very small, per Sport NZ.",
    "ci95_low": "Approximate lower 95% limit for the rate: rate -/+ 1.96 x sqrt(rate x (1 - rate) / unweighted base). Ignores survey weighting, so it is a floor on the real uncertainty.",
    "ci95_high": "Approximate upper 95% limit for the rate (see ci95_low).",
    "is_team_ball_sport": "1 if the activity is one of the ten team ball sports used for the like-for-like rank (our choice, not Sport NZ's).",
    "source_sheet": "Sheet of the Active NZ workbook the figure came from.", "source_cell": "Exact cell of the Active NZ workbook the figure came from.",
    "dimension": "Profile block: region_rst (Regional Sports Trust), age or gender.", "category": "Category within the profile block (e.g. Male, 12 to 14 years, Sport Wellington).",
    "is_rollup": "1 for NET rows and the Auckland combined row (Aktive / Auckland combined): they add up other rows, so never sum them with their parts.",
    "share": "Share of basketball PLAYERS (0 to 1) in this category. Not a participation rate.",
    "base_note": "'small (<100)' or 'very small (<30)' when the number of players behind the share is low; blank otherwise.",
    "region_code": "Stats NZ region code.", "age_group": "Stats NZ age group: five-year bands, plus aggregates 0-14, 15-39, 40-64, 65-* and total (do not add bands and aggregates together).",
    "sex": "Male, Female or Total.", "population": "Estimated resident population (people) at 30 June.",
    "is_provisional": "1 for the latest year in the Stats NZ file (2025), which Stats NZ publishes as provisional.",
    "check_status": "not_checked until the row is compared with the live register page, then checked.",
    "data_origin": "'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up.",
    "rule_id": "Rule identifier DQ01-DQ14.", "rule_name": "Short rule name.", "severity": "blocking / major / minor.",
    "auto_fixable": "1 if the pipeline fixes it automatically, 0 if the association must correct the record.",
    "description": "Plain-English description of the rule.", "detail": "Extra context, e.g. which record a duplicate copies.",
    "campaign_id": "Campaign identifier.", "campaign_name": "Campaign display name.", "channel": "Marketing channel.",
    "audience": "Target audience segment.", "objective": "Registration or Re-engagement.", "start_date": "Campaign start date.",
    "end_date": "Campaign end date.", "week_start": "Monday of the reporting week.", "impressions": "Impressions or people reached.",
    "clicks": "Clicks or link/QR visits.", "conversions": "Registrations attributed to the campaign.", "spend_nzd": "Spend in NZD (includes a small staff-time allowance for owned channels).",
    "date": "Calendar date.", "channel_group": "GA4-style default channel group.", "device": "desktop / mobile / tablet.",
    "sessions": "Sessions.", "engaged_sessions": "Engaged sessions (GA4 definition).", "active_users": "Active users.",
    "registration_starts": "Registration form started (key event).", "registration_completes": "Registration completed (key event).",
    "event_id": "Event identifier.", "event_name": "Event display name.", "event_type": "Event type.", "venue_region": "Region where the event was held.",
    "event_date": "Event date.", "capacity": "Venue capacity for the event.", "ticket_type": "General / Student / Family / Complimentary (or 'No ticket' in survey).",
    "sales_channel": "Online or Door.", "quantity": "Tickets sold.", "unit_price_nzd": "Price per ticket, NZD.", "revenue_nzd": "quantity x unit price.",
    "respondent_id": "Anonymous respondent id.", "survey_date": "Date of response.", "games_attended_last_season": "0, 1-2, 3-5 or 6+.",
    "nps_score": "0-10 likelihood to recommend. Promoter 9-10, detractor 0-6, NPS = %promoters - %detractors.",
    "main_barrier": "Main barrier to attending more games.", "preferred_channel": "Preferred channel for communication.",
    "category_id": "Finance category id (R = revenue, E = expense).", "category_name": "Finance category name.",
    "category_type": "Revenue or Expense.", "month": "Month, YYYY-MM.", "budget_nzd": "Budgeted amount, NZD.", "actual_nzd": "Actual amount, NZD.",
}


def main() -> None:
    con = sqlite3.connect(DB)
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    out = ["# Data dictionary", "",
           "Generated from the live schema by `src/make_data_dictionary.py`. Every table below is in `db/insights.sqlite`.",
           "All data is **synthetic** unless a row's `data_origin` says `real`.", ""]
    missing = []
    for t in tables:
        out += [f"## {t}", "", TABLE_NOTES.get(t, ""), "", "| Column | Type | Key | Description |", "|---|---|---|---|"]
        fks = {r[3]: f"FK to {r[2]}.{r[4]}" for r in con.execute(f"PRAGMA foreign_key_list({t})")}
        for _, name, typ, notnull, _, pk in con.execute(f"PRAGMA table_info({t})"):
            if name not in COLS:
                missing.append((t, name))
            key = "PK" if pk else fks.get(name, "")
            out.append(f"| {name} | {typ} | {key} | {COLS.get(name, '')} |")
        out.append("")
    if missing:
        raise SystemExit(f"Columns without a description: {missing}")
    (ROOT / "docs" / "data_dictionary.md").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote docs/data_dictionary.md ({len(tables)} tables)")


if __name__ == "__main__":
    main()
