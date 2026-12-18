"""Write powerbi/reconciliation_targets.csv: expected values from SQL to check Power BI measures against.

The power_bi_value, pass_fail and notes columns are filled by hand from the report and are preserved on re-run.

Run after run_queries.py:  python src/make_reconciliation.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "reports" / "query_results"
rd = lambda n: pd.read_csv(R / f"{n}.csv")


def main() -> None:
    rows = []

    def add(page, measure, ctx, val, fmt, src):
        rows.append({"check_id": f"UAT-{len(rows) + 1:02d}", "page": page, "measure": measure, "filter_context": ctx,
                     "expected_value": val, "format": fmt, "source_query": src, "power_bi_value": "", "pass_fail": "", "notes": ""})

    q1 = rd("q01_registrations_by_season").set_index("season")
    q2 = rd("q02_yoy_growth").set_index("season")
    for s in (2024, 2025):
        add("Executive", "Unique Registrations", f"season = {s}", int(q1.loc[s, "unique_registrations"]), "#,##0", "q01")
    add("Executive", "Raw Rows", "season = 2025", int(q1.loc[2025, "raw_rows"]), "#,##0", "q01")
    add("Executive", "Overstatement %", "season = 2025", round(float(q1.loc[2025, "overstatement_pct"]), 2), "0.00%", "q01")
    add("Executive", "YoY %", "season = 2025", round(float(q2.loc[2025, "yoy_pct"]), 1), "0.0%", "q02")
    q9 = rd("q09_contactable_audience").set_index("season")
    add("Executive", "Contactable %", "season = 2025", float(q9.loc[2025, "contactable_pct"]), "0.0%", "q09")
    q4 = rd("q04_retention_by_season").set_index("season")
    for s in (2023, 2024):
        add("Participation & DQ", "Retention %", f"season = {s}", float(q4.loc[s, "retention_pct"]), "0.0%", "q04")
    q5 = rd("q05_retention_by_programme_2024_to_2025")
    top = q5.iloc[0]
    add("Participation & DQ", "Retention %", f"season = 2024, programme = {top['programme_name']}", float(top["retention_pct"]), "0.0%", "q05")
    q7 = rd("q07_associations_needing_data_support_2025").iloc[0]
    add("Participation & DQ", "% Records With Serious Issue", f"season = 2025, association = {q7['association_code']}", float(q7["pct_serious"]), "0.0%", "q07")
    q10 = rd("q10_campaign_efficiency_by_channel").set_index("channel")
    for ch in ("Email", "Instagram"):
        add("Marketing, Web & Fans", "Cost per Registration", f"channel = {ch}", float(q10.loc[ch, "cost_per_registration"]), "$0.00", "q10")
    q11 = rd("q11_web_funnel_by_device").set_index("device")
    for d in ("mobile", "desktop"):
        add("Marketing, Web & Fans", "Completion Rate", f"device = {d}", float(q11.loc[d, "completion_rate_pct"]), "0.0%", "q11")
    q14 = rd("q14_nps_by_attendance").set_index("games_attended")
    for g in ("0", "6+"):
        add("Marketing, Web & Fans", "NPS", f"games attended = {g}", float(q14.loc[g, "nps"]), "0.0", "q14")
    q16 = rd("q16_ticketing_by_event_type").set_index("event_type")
    add("Marketing, Web & Fans", "Sell-through %", "event type = International Test (home)", float(q16.loc["International Test (home)", "sell_through_pct"]), "0.0%", "q16")
    q18 = rd("q18_budget_vs_actual_by_category")
    rev, exp = q18[q18.category_type == "Revenue"], q18[q18.category_type == "Expense"]
    add("Finance", "Net Budget", "calendar 2025", round(float(rev.budget_nzd.sum() - exp.budget_nzd.sum())), "$#,##0", "q18")
    add("Finance", "Net Actual", "calendar 2025", round(float(rev.actual_nzd.sum() - exp.actual_nzd.sum())), "$#,##0", "q18")
    add("Finance", "Ticketing reconciliation difference", "all months", float(rd("q20_ticketing_reconciliation")["difference"].abs().sum()), "$0.00", "q20")
    out = ROOT / "powerbi" / "reconciliation_targets.csv"
    df = pd.DataFrame(rows)
    # Keep the Power BI results already logged by hand, so re-running the pipeline does not blank them.
    # A logged row is kept only while its check and expected value are unchanged.
    if out.exists():
        old = pd.read_csv(out, dtype=str).fillna("").set_index("check_id")
        for i, r in df.iterrows():
            cid = r["check_id"]
            if cid in old.index and old.loc[cid, "filter_context"] == r["filter_context"] \
                    and abs(float(old.loc[cid, "expected_value"]) - float(r["expected_value"])) < 1e-9:
                for col in ("power_bi_value", "pass_fail", "notes"):
                    if col in old.columns:
                        df.at[i, col] = old.loc[cid, col]
    df.to_csv(out, index=False)
    print(f"Wrote {len(rows)} reconciliation checks -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
