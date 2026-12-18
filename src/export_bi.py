"""Export tidy CSVs for Power BI (powerbi/data/) from the SQLite database.

Run: python src/export_bi.py
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from run_queries import parse_queries

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "insights.sqlite"
OUT = ROOT / "powerbi" / "data"

TABLES = ["dim_association", "dim_programme", "fact_registration", "dim_dq_rule", "dq_issue", "dim_campaign",
          "fact_campaign_week", "fact_web_daily", "dim_event", "fact_ticket_sales", "fact_survey",
          "dim_finance_category", "fact_finance_month",
          "dim_real_charity", "fact_real_charity_return",
          "fact_real_active_nz_rate", "fact_real_active_nz_profile", "fact_real_population"]  # the last five are REAL data: Power BI "Real-world context" page only, no relationships


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    for t in TABLES:
        df = pd.read_sql_query(f"SELECT * FROM {t}", con)
        if t == "fact_finance_month":
            df["month_start"] = pd.to_datetime(df["month"] + "-01").dt.date
        df.to_csv(OUT / f"{t}.csv", index=False)

    # calendar table so every date-based visual uses one shared date dimension
    d = pd.DataFrame({"date": pd.date_range("2023-01-01", "2025-12-31")})
    d["year"] = d["date"].dt.year
    d["quarter"] = "Q" + d["date"].dt.quarter.astype(str)
    d["month_number"] = d["date"].dt.month
    d["month_name"] = d["date"].dt.strftime("%b")
    d["year_month"] = d["date"].dt.strftime("%Y-%m")
    d["week_start"] = (d["date"] - pd.to_timedelta(d["date"].dt.dayofweek, unit="D")).dt.date
    d["date"] = d["date"].dt.date
    d.to_csv(OUT / "dim_date.csv", index=False)

    pd.DataFrame({"season": [2023, 2024, 2025]}).to_csv(OUT / "dim_season.csv", index=False)  # one slicer for registration and retention visuals

    # shareable association-level counts with small-number suppression flag
    q = parse_queries((ROOT / "sql" / "analysis.sql").read_text())["q21_association_programme_counts_with_suppression"]
    pd.read_sql_query(q, con).to_csv(OUT / "agg_association_programme_season.csv", index=False)
    q22 = parse_queries((ROOT / "sql" / "analysis.sql").read_text())["q22_person_season_retention_flags"]
    pd.read_sql_query(q22, con).to_csv(OUT / "fact_person_season.csv", index=False)
    q23 = parse_queries((ROOT / "sql" / "analysis.sql").read_text())["q23_real_association_finance_summary"]
    pd.read_sql_query(q23, con).to_csv(OUT / "agg_real_charity_summary.csv", index=False)  # REAL data, one row per charity
    for q, f in [("q24_real_basketball_participation_trend", "agg_real_basketball_participation.csv"),
                 ("q25_real_team_ball_sport_rank_2023", "agg_real_team_sport_rank_2023.csv"),
                 ("q26_real_basketball_player_profile_2023", "agg_real_basketball_player_profile_2023.csv")]:
        pd.read_sql_query(parse_queries((ROOT / "sql" / "analysis.sql").read_text())[q], con).to_csv(OUT / f, index=False)
    con.close()
    print(f"Exported {len(TABLES) + 8} CSVs -> {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
