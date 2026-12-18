# Requirements and UAT (mini "Data & Digital Project")

A worked example of requirements capture, testing, UAT and KPI measurement for a sport-organisation analytics project. The stakeholders below are **hypothetical personas** (a CFO, marketing, community and commercial leads, and association administrators), not real people or real conversations.

## Stakeholders and what each needs

| Persona | Decision they make | What they need from the report |
|---|---|---|
| CFO | Whether the budget is on track; where to cut or invest | Net result vs budget, the 2-3 categories driving variance, and confidence the numbers reconcile |
| GM Brand, Marketing & Engagement | Where marketing spend goes | Cost per registration by channel, web funnel problems, contactable audience size |
| Community team | Which associations need support | Registrations and growth by region, retention by programme, association data-quality league table |
| Commercial team | Ticketing and event decisions | Sell-through and yield by event type; online vs door split |
| Association administrators | What to fix in their registration data | A plain list of issues by rule, with the fix |

## Requirements

| ID | Requirement | Priority | Acceptance criterion | Evidence |
|---|---|---|---|---|
| REQ-01 | Report unique registrations by season, region and programme with duplicates removed | Must | Unique count for 2025 = SQL q01; raw vs unique both shown | UAT-01 to UAT-04 |
| REQ-02 | Show growth and retention | Must | YoY and retention match SQL q02 and q04; people who cannot be tracked are disclosed | UAT-05, UAT-07 to UAT-09 |
| REQ-03 | Identify records that need fixing, by rule and association | Must | Every rule has a count; association league table sorts by % serious issues | UAT-10; `dq_issue` |
| REQ-04 | Show the contactable audience | Should | Contactable % matches SQL q09 | UAT-06 |
| REQ-05 | Compare campaign channels on cost and conversion | Must | Cost per registration matches SQL q10 for each channel | UAT-11, UAT-12 |
| REQ-06 | Show the web registration funnel by device and channel | Should | Start and completion rates match SQL q11 | UAT-13, UAT-14 |
| REQ-07 | Show fan sentiment and barriers | Could | NPS matches SQL q14 | UAT-15, UAT-16 |
| REQ-08 | Show ticketing sell-through and yield by event type | Should | Matches SQL q16 | UAT-17 |
| REQ-09 | Show budget vs actual with correct favourable/unfavourable direction | Must | Net budget and net actual match SQL q18; sign convention documented | UAT-18, UAT-19 |
| REQ-10 | Finance and ticketing detail reconcile | Must | Monthly difference is 0.00 | UAT-20; SQL q20 |
| REQ-11 | No personal identifiers in reporting data; small groups suppressed | Must | `fact_registration` has no name, email or DOB columns; counts < 10 flagged | automated test `test_analytic_table_has_no_personal_identifiers` |
| REQ-12 | Every number traceable to a definition | Must | `docs/kpi_definitions.md` covers every KPI on the dashboard | review |
| REQ-13 | Synthetic data always labelled | Must | `data_origin` on every fact table; disclosure on every dashboard page footer | automated test `test_every_fact_row_is_labelled_with_data_origin` |

## Test log

**Automated (49 tests, `pytest tests`)**: helper functions, duplicate handling, rules scored against injected defects (duplicates: about 99.6% recall, 99.2% precision), no PII in the analytic table, counts reconcile, queries run, ticketing reconciles, retention table matches retention query.

**Power BI user acceptance** — complete `powerbi/reconciliation_targets.csv`: open the report, set the stated filters, and type the number shown into `power_bi_value`; mark `pass_fail`. Percentages in that file are in percentage points (3.52 means 3.52%).

| Check | Result | Notes |
|---|---|---|
| All 20 reconciliation targets pass | PASS (18 Dec 2026) | Checked with DAX queries; UAT-19 differs by $1.30 because SQL rounds categories before summing (tolerance $2) |
| Slicers (season, region, programme) change every visual on the page | _to complete_ | |
| Colour contrast and colour-blind-safe palette checked | _to complete_ | |
| Every page footer shows the synthetic-data disclosure | PASS (18 Dec 2026) | Checked by eye on all seven page screenshots; the two real-data pages carry the real-data wording instead |
| Report opens and refreshes from the `powerbi/data/` CSVs on a second machine | _to complete_ | |

## Open questions for a real project (would ask on day one)
1. What counts as one "participant": a person, a registration, or a person-season?
2. Does the registration platform expose a stable person identifier across associations?
3. Which associations can already see their own analytics, and what do they use it for?
4. Which consent wording and fields exist today, and who owns changing them?
5. Who signs off a KPI definition change?
