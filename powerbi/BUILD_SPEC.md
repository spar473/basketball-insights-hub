# Power BI build spec (Windows, Power BI Desktop)

Estimated 8 to 9 hours for the four synthetic-data pages (plus two real-data context pages) if you follow the order below. All inputs are the CSVs in `powerbi/data/`. After building, complete `reconciliation_targets.csv` (20 checks) so every number is verified against SQL.

**Footer on every page (text box):** *Synthetic demonstration data. Not Basketball New Zealand data. Independent portfolio project.*

## 0. Import (30 min)
1. Home > Get data > Text/CSV, and load every file in `powerbi/data/` (26 files; the nine files with `real` in their name are REAL data and feed page 5 only: `dim_real_charity`, `fact_real_charity_return`, `fact_real_active_nz_rate`, `fact_real_active_nz_profile`, `fact_real_population`, `agg_real_charity_summary`, `agg_real_basketball_participation`, `agg_real_team_sport_rank_2023`, `agg_real_basketball_player_profile_2023`. Do not relate any of them to the synthetic tables). Use **Transform Data**, not Load, so you can set types.
2. Set data types in Power Query:
   - **Date**: `dim_date[date]`, `dim_date[week_start]`, `fact_web_daily[date]`, `fact_campaign_week[week_start]`, `dim_campaign[start_date]`, `dim_campaign[end_date]`, `dim_event[event_date]`, `fact_finance_month[month_start]`, `fact_real_charity_return[year_end]`, `fact_survey[survey_date]`, `fact_registration[registration_date]`
   - **Whole number**: all `season`, `is_duplicate`, `contactable`, `include_in_age_analysis`, `suppress`, `returned_next_season`
   - **Text** (keep as text): `games_attended_last_season` ("1-2" and "6+" are text)
3. Close & Apply. View > Themes > Browse for themes > `theme_okabe_ito.json`.

## 1. Model (20 min): Model view, single-direction, one-to-many
| From (one) | To (many) |
|---|---|
| `dim_association[association_code]` | `fact_registration[association_code]` |
| `dim_programme[programme_id]` | `fact_registration[programme_id]` |
| `fact_registration[registration_id]` | `dq_issue[registration_id]` |
| `dim_dq_rule[rule_id]` | `dq_issue[rule_id]` |
| `dim_campaign[campaign_id]` | `fact_campaign_week[campaign_id]` |
| `dim_event[event_id]` | `fact_ticket_sales[event_id]` |
| `dim_finance_category[category_id]` | `fact_finance_month[category_id]` |
| `dim_date[date]` | `fact_web_daily[date]` |
| `dim_date[date]` | `fact_campaign_week[week_start]` |
| `dim_date[date]` | `fact_finance_month[month_start]` |
| `dim_season[season]` | `fact_registration[season]` |
| `dim_season[season]` | `fact_person_season[season]` |
| `dim_programme[programme_id]` | `fact_person_season[programme_id]` |
| `dim_association[association_code]` | `fact_person_season[association_code]` |
| `dim_real_charity[charity_number]` | `fact_real_charity_return[charity_number]` |

`fact_survey`, `agg_association_programme_season` and `agg_real_charity_summary` stay unrelated. **Never create a relationship between a real table and a synthetic one.**

`fact_survey` and `agg_association_programme_season` stay unrelated (they have their own slicers). Hide the key columns in the report view. Mark `dim_date` as a date table.

## 2. Measures (45 min): create a table "Measures" (Enter data, empty) and add these
```DAX
Raw Rows = COUNTROWS(fact_registration)
Unique Registrations = CALCULATE(COUNTROWS(fact_registration), fact_registration[is_duplicate] = 0)
Surplus Duplicates = [Raw Rows] - [Unique Registrations]
Overstatement % = DIVIDE([Raw Rows], [Unique Registrations]) - 1
Registrations PY =
    CALCULATE([Unique Registrations], REMOVEFILTERS(fact_registration[season]),
              fact_registration[season] = SELECTEDVALUE(fact_registration[season]) - 1)
YoY % = DIVIDE([Unique Registrations] - [Registrations PY], [Registrations PY])
Contactable % = DIVIDE(CALCULATE(SUM(fact_registration[contactable])), [Unique Registrations])
Records With Serious Issue =
    CALCULATE(DISTINCTCOUNT(dq_issue[registration_id]), dq_issue[severity] IN {"blocking", "major"})
% Records With Serious Issue = DIVIDE([Records With Serious Issue], [Raw Rows])
Retention % = AVERAGE(fact_person_season[returned_next_season])
Trackable % = DIVIDE(CALCULATE(COUNTROWS(fact_registration), NOT ISBLANK(fact_registration[person_key])), [Raw Rows])

Impressions = SUM(fact_campaign_week[impressions])
Clicks = SUM(fact_campaign_week[clicks])
Campaign Registrations = SUM(fact_campaign_week[conversions])
Spend = SUM(fact_campaign_week[spend_nzd])
CTR = DIVIDE([Clicks], [Impressions])
Click To Registration % = DIVIDE([Campaign Registrations], [Clicks])
Cost per Registration = DIVIDE([Spend], [Campaign Registrations])
Value per Registration (assumed) =
    CALCULATE(AVERAGE(fact_registration[fee_paid_nzd]), fact_registration[season] = 2025,
              fact_registration[is_duplicate] = 0, fact_registration[fee_paid_nzd] >= 0, fact_registration[fee_paid_nzd] <= 400)
ROI (assumed) = DIVIDE([Campaign Registrations] * [Value per Registration (assumed)] - [Spend], [Spend])

Sessions = SUM(fact_web_daily[sessions])
Engaged Sessions = SUM(fact_web_daily[engaged_sessions])
Reg Starts = SUM(fact_web_daily[registration_starts])
Reg Completes = SUM(fact_web_daily[registration_completes])
Start Rate = DIVIDE([Reg Starts], [Sessions])
Completion Rate = DIVIDE([Reg Completes], [Reg Starts])
Engagement Rate = DIVIDE([Engaged Sessions], [Sessions])

NPS =
    VAR n = COUNTROWS(fact_survey)
    VAR promoters = COUNTROWS(FILTER(fact_survey, fact_survey[nps_score] >= 9))
    VAR detractors = COUNTROWS(FILTER(fact_survey, fact_survey[nps_score] <= 6))
    RETURN DIVIDE(promoters - detractors, n) * 100

Tickets Issued = SUM(fact_ticket_sales[quantity])
Ticket Revenue = SUM(fact_ticket_sales[revenue_nzd])
Sell-through % = DIVIDE([Tickets Issued], SUM(dim_event[capacity]))

Budget = SUM(fact_finance_month[budget_nzd])
Actual = SUM(fact_finance_month[actual_nzd])
Variance = [Actual] - [Budget]
Variance % = DIVIDE([Variance], [Budget])
Favourable Variance =
    IF(SELECTEDVALUE(dim_finance_category[category_type]) = "Revenue", [Variance], -[Variance])
Revenue Actual = CALCULATE([Actual], dim_finance_category[category_type] = "Revenue")
Expense Actual = CALCULATE([Actual], dim_finance_category[category_type] = "Expense")
Revenue Budget = CALCULATE([Budget], dim_finance_category[category_type] = "Revenue")
Expense Budget = CALCULATE([Budget], dim_finance_category[category_type] = "Expense")
Net Actual = [Revenue Actual] - [Expense Actual]
Net Budget = [Revenue Budget] - [Expense Budget]
Net Variance = [Net Actual] - [Net Budget]
```
Notes:
- Use `dim_season[season]` for the season slicer on every page: it filters both registration and retention visuals. Do not use `fact_registration[season]` directly in slicers.
- `Retention %` for 2025 is blank by design (no 2026 season yet): say so in a text box.
- **Check each measure against `reconciliation_targets.csv` as you create it**, not at the end.

## 3. Pages

### Page 1: Executive summary (audience: CFO / SLT)
- Cards (top row): **Unique Registrations**, **YoY %**, **Overstatement %**, **Contactable %**, **Net Actual** (with `Net Budget` as the reference label), **Cost per Registration** (all channels).
- Slicer: `dim_season[season]` (single select, default 2025).
- Clustered column: Unique Registrations by season (shows growth), Raw Rows as a second series.
- Bar: **Favourable Variance** by `category_name` from `dim_finance_category` (diverging, positive = favourable; sort ascending; use theme blue for positive, orange for negative).
- Three text boxes titled **Decision 1/2/3** with one line each (copy from `docs/executive_brief.md`).
- Checks: UAT-01 to UAT-06, UAT-18, UAT-19.

### Page 2: Participation and data quality (audience: Community team, associations)
- Slicers: `dim_season[season]`, Programme, Region (`dim_association[region]`).
- Bar: Unique Registrations by region; second bar or small table: **YoY %** by region (color scale).
- Clustered bar: **Retention %** by programme (`dim_programme[programme_name]`, using `fact_person_season`). Add a card **Trackable %** next to it with the caption "Retention covers only people we can follow."
- Bar: issues by rule (`dim_dq_rule[rule_name]`, count of `dq_issue[registration_id]`), coloured by `severity`.
- Matrix: association league table: `association_code`, `region`, Raw Rows, % Records With Serious Issue; conditional-format the percentage (data bars), sort descending. **Hide any row where the count is under 10** (use `agg_association_programme_season[suppress]` as a visual-level filter or add a note).
- Checks: UAT-07 to UAT-10.

### Page 3: Marketing, web and fans (audience: GM Brand, Marketing & Engagement; Commercial)
- Table/bar: channel, Spend, Campaign Registrations, **Cost per Registration**, CTR, **ROI (assumed)**. Add the footnote: *ROI uses an assumed value per registration (mean 2025 fee).*
- Scatter: x = Spend, y = Campaign Registrations, bubble = channel (label each point).
- Funnel (or clustered bar): Sessions → Reg Starts → Reg Completes, split by `device`; card **Completion Rate** per device.
- Line: Sessions by month (`dim_date[year_month]`) with Reg Completes on a secondary axis.
- Bar: **NPS** by `games_attended_last_season` (sort: 0, 1-2, 3-5, 6+). Bar: `main_barrier` share among respondents where games attended = "0".
- Bar: **Sell-through %** by `event_type`; small table: Ticket Revenue and online share.
- Checks: UAT-11 to UAT-17.

### Page 4: Finance (audience: CFO)
- Cards: Revenue Actual, Expense Actual, **Net Actual**, **Net Variance**.
- Clustered bar: Budget and Actual by `category_name`; matrix of Variance and Variance % with the `Favourable Variance` sign shown by conditional-format font colour.
- Line: cumulative net result: build a measure `Cumulative Net Actual = CALCULATE([Net Actual], FILTER(ALL(dim_date), dim_date[date] <= MAX(dim_date[date])))` and the budget equivalent, by `dim_date[year_month]`.
- Card: **Ledger check** (whole year; difference must be 0.00): `Ledger Check = [Ticket Revenue] - CALCULATE([Actual], dim_finance_category[category_id] = "R4")` with the slicer cleared. The month-by-month check is SQL q20 and the Excel workbook.
- Checks: UAT-18 to UAT-20.

### Page 5: Real-world context (REAL data only; audience: anyone checking whether the method works on real data)
**Footer on this page only, replacing the synthetic footer:** *Real public data: Charities Register annual returns (register.charities.govt.nz). Not Basketball New Zealand data. Independent portfolio project.*
- Title states the finding once the figures are checked, for example "Across 8 regional associations, surplus margins over the last five returns ranged from about -7.5% to +6.5%". Do not publish the title until `returns_checked` equals `returns_used` for every association.
- Bar (from `agg_real_charity_summary`): `pooled_margin_last5_pct` by `charity_name`, sorted descending, with data labels. Use the theme blue for positive and orange for negative.
- Table (same source): `latest_year_end`, `latest_income_nzd`, `latest_expenditure_nzd`, `latest_margin_pct`, `deficit_years_in_last5`, `returns_checked`.
- Line (from `fact_real_charity_return`): `total_income_nzd` by `year_end`, one line per charity, log axis off, so growth and dips are comparable; keep it to a small multiple if eight lines are unreadable.
- Text box: *Balance dates differ (30 Sep, 31 Dec, 31 Aug, 31 Mar), so compare the five-return figures, not a single year. Surplus margin is (income - expenditure) / income; grants and one-off items can move it.*
- **Second block: Sport NZ participation (REAL, Active NZ 2023 survey; Stats NZ population).** Put a small label above it: *Real public data: Sport NZ Active NZ survey tables 2023 (Verian fieldwork) and Stats NZ population estimates. Survey estimates with sampling error. Not Basketball New Zealand data.*
  - Line with error band (from `agg_real_basketball_participation`): `rate` by `year` for `young_people_5_17` / `last_7_days` and `adults_18_plus` / `last_7_days` (the same 7-day period, so they share an axis); add `ci95_low` and `ci95_high` as the band. Leave out 2020 (no survey) and say so in a note; do not interpolate. Put the adults' 12-month series on its own small chart, never on the same axis as the 7-day series.
  - Bar (from `agg_real_team_sport_rank_2023`): `rate` by `activity`, one chart per `population_group` and `period`, sorted descending, basketball highlighted (Okabe-Ito orange, others grey). Title from the data: basketball is second to football among ten team ball sports in all three groups; netball ties it for adults' last 7 days.
  - Cards: `est_players` for 2023 (young people last 7 days, adults last 12 months) from `agg_real_basketball_participation`, each with `est_players_low` and `est_players_high` and the footnote *Rate x Stats NZ population at 30 June 2023; 15-19 band split 60/40 to get 15-17. Survey interval ignores weighting, so the true range is wider.* Only 2018 and 2023 have a population year; do not fill other years.
  - Bar (from `agg_real_basketball_player_profile_2023`, filter `dimension = "gender"` and again `"age"`): who plays. Title it "Who plays" and state it is the make-up of players, not a participation rate. For `region_rst`, show a sorted bar for young people only and a note that the adult base is 142 players; do not rank adults by region.
  - Do not draw a map or rank regions by participation rate: the workbook gives no regional rates (see `docs/source_register.csv`, REAL-01).
- Checks: no formal UAT row. Spot-check two bars against query q23 (`reports/query_results/q23_real_association_finance_summary.csv`), and the 2023 young-people and adult-12-month cards against q24 and the workbook itself: `YoungPeople_Participation!G189` (basketball, 11.9% of 5-17s, last 7 days) and `Adults_Participation!G136` (4.8% of adults, last 12 months).

## 4. Polish (30 min)
- Titles state the finding where you can ("Mobile completes registration 52% of the time vs 72% on desktop").
- Consistent order, number formats ($#,##0; 0.0%), no 3D, no pie charts, max 8 colours, never colour alone (add labels).
- Alt text on every visual; keyboard tab order reviewed. Check contrast.
- Use bookmarks sparingly. Reset slicers to defaults before screenshots.

## 5. Evidence to export
- `images/00_home.png` ... `images/06_real_context_b.png` (screenshots, slicers reset).
- Save the `.pbix` as `powerbi/Basketball_Insights_final.pbix` (it is a binary; commit via Git LFS or attach to a GitHub release if over 100 MB; this one should be small).
- 2-minute screen recording (Windows Game Bar `Win+G`, or Loom): one page per 30 seconds, finishing on "what I'd do first if this were real".
