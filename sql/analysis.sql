-- Reporting queries for the Basketball Insights Hub (SQLite).
-- Each block starts with "-- name: <id>" and is run by src/run_queries.py.
-- Level: joins, filters, aggregations, plus a few CTEs and window functions.
-- All figures come from SYNTHETIC data unless data_origin = 'real'.

-- name: q01_registrations_by_season
-- Headline registrations with and without duplicates.
-- overstatement_pct = how much higher the raw count is than the true unique count (raw / unique - 1).
-- duplicate_share_of_rows_pct = share of export rows that are surplus copies (a different number; both shown to avoid confusion).
SELECT season,
       COUNT(*)                                                        AS raw_rows,
       SUM(CASE WHEN is_duplicate = 0 THEN 1 ELSE 0 END)               AS unique_registrations,
       SUM(is_duplicate)                                               AS surplus_duplicates,
       ROUND(100.0 * SUM(is_duplicate) / COUNT(*), 2)                  AS duplicate_share_of_rows_pct,
       ROUND(100.0 * (CAST(COUNT(*) AS REAL) / SUM(CASE WHEN is_duplicate = 0 THEN 1 ELSE 0 END) - 1), 2) AS overstatement_pct
FROM fact_registration
GROUP BY season
ORDER BY season;

-- name: q02_yoy_growth
WITH s AS (
    SELECT season, COUNT(*) AS regs
    FROM fact_registration
    WHERE is_duplicate = 0
    GROUP BY season
)
SELECT season,
       regs,
       LAG(regs) OVER (ORDER BY season) AS prev_season_regs,
       ROUND(100.0 * (regs - LAG(regs) OVER (ORDER BY season)) / LAG(regs) OVER (ORDER BY season), 1) AS yoy_pct
FROM s
ORDER BY season;

-- name: q03_region_growth_2024_to_2025
WITH r AS (
    SELECT region, season, COUNT(*) AS regs
    FROM fact_registration
    WHERE is_duplicate = 0 AND season IN (2024, 2025)
    GROUP BY region, season
)
SELECT a.region,
       b.regs AS regs_2024,
       a.regs AS regs_2025,
       ROUND(100.0 * (a.regs - b.regs) / b.regs, 1) AS yoy_pct
FROM r a
JOIN r b ON a.region = b.region AND a.season = 2025 AND b.season = 2024
ORDER BY yoy_pct DESC;

-- name: q04_retention_by_season
-- Of people registered in season S (with a usable person key), what share registered again in S+1?
WITH p AS (
    SELECT DISTINCT person_key, season
    FROM fact_registration
    WHERE person_key IS NOT NULL
)
SELECT a.season,
       COUNT(*)                                                       AS people,
       SUM(CASE WHEN b.person_key IS NOT NULL THEN 1 ELSE 0 END)      AS registered_next_season,
       ROUND(100.0 * SUM(CASE WHEN b.person_key IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS retention_pct
FROM p a
LEFT JOIN p b ON a.person_key = b.person_key AND b.season = a.season + 1
WHERE a.season < 2025
GROUP BY a.season
ORDER BY a.season;

-- name: q05_retention_by_programme_2024_to_2025
WITH p AS (
    SELECT DISTINCT person_key, season, programme_id
    FROM fact_registration
    WHERE person_key IS NOT NULL
)
SELECT g.programme_name,
       COUNT(*)                                                       AS people_2024,
       SUM(CASE WHEN b.person_key IS NOT NULL THEN 1 ELSE 0 END)      AS back_in_2025,
       ROUND(100.0 * SUM(CASE WHEN b.person_key IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS retention_pct
FROM p a
JOIN dim_programme g ON g.programme_id = a.programme_id
LEFT JOIN p b ON a.person_key = b.person_key AND b.season = 2025
WHERE a.season = 2024
GROUP BY g.programme_name
ORDER BY retention_pct DESC;

-- name: q06_person_key_coverage
-- Retention can only be measured where a person can be tracked. How much of each season is trackable?
SELECT season,
       COUNT(*) AS rows_total,
       SUM(CASE WHEN person_key IS NOT NULL THEN 1 ELSE 0 END) AS trackable,
       ROUND(100.0 * SUM(CASE WHEN person_key IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS trackable_pct
FROM fact_registration
GROUP BY season
ORDER BY season;

-- name: q07_associations_needing_data_support_2025
-- Share of each association's 2025 records carrying a blocking or major issue.
SELECT a.association_code,
       a.region,
       COUNT(DISTINCT r.registration_id) AS records_2025,
       COUNT(DISTINCT CASE WHEN i.severity IN ('blocking', 'major') THEN r.registration_id END) AS records_with_serious_issue,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN i.severity IN ('blocking', 'major') THEN r.registration_id END)
             / COUNT(DISTINCT r.registration_id), 1) AS pct_serious
FROM fact_registration r
JOIN dim_association a ON a.association_code = r.association_code
LEFT JOIN dq_issue i ON i.registration_id = r.registration_id
WHERE r.season = 2025
GROUP BY a.association_code, a.region
ORDER BY pct_serious DESC
LIMIT 10;

-- name: q08_issues_by_rule
SELECT d.rule_id, d.rule_name, d.severity,
       CASE WHEN d.auto_fixable = 1 THEN 'auto' ELSE 'needs association' END AS fix_route,
       COUNT(*) AS issues,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_registration), 2) AS pct_of_all_records
FROM dq_issue i
JOIN dim_dq_rule d ON d.rule_id = i.rule_id
GROUP BY d.rule_id, d.rule_name, d.severity, d.auto_fixable
ORDER BY issues DESC;

-- name: q09_contactable_audience
-- Contactable = consent recorded as Y AND a valid email AND not a surplus duplicate.
-- A CRM audience can only be built from these records.
SELECT season,
       SUM(CASE WHEN is_duplicate = 0 THEN 1 ELSE 0 END) AS unique_registrations,
       SUM(contactable)                                  AS contactable,
       ROUND(100.0 * SUM(contactable) / SUM(CASE WHEN is_duplicate = 0 THEN 1 ELSE 0 END), 1) AS contactable_pct
FROM fact_registration
GROUP BY season
ORDER BY season;

-- name: q10_campaign_efficiency_by_channel
-- ROI uses an ASSUMED value per registration = mean 2025 fee paid (documented assumption, not a real margin).
WITH fee AS (
    SELECT AVG(fee_paid_nzd) AS avg_fee
    FROM fact_registration
    WHERE season = 2025 AND is_duplicate = 0 AND fee_paid_nzd BETWEEN 0 AND 400
)
SELECT c.channel,
       SUM(f.impressions)                                              AS impressions,
       SUM(f.clicks)                                                   AS clicks,
       SUM(f.conversions)                                              AS registrations,
       ROUND(100.0 * SUM(f.clicks) / SUM(f.impressions), 2)            AS ctr_pct,
       ROUND(100.0 * SUM(f.conversions) / NULLIF(SUM(f.clicks), 0), 2) AS click_to_reg_pct,
       ROUND(SUM(f.spend_nzd), 0)                                      AS spend_nzd,
       ROUND(SUM(f.spend_nzd) / NULLIF(SUM(f.conversions), 0), 2)      AS cost_per_registration,
       ROUND((SUM(f.conversions) * fee.avg_fee - SUM(f.spend_nzd)) / NULLIF(SUM(f.spend_nzd), 0), 2) AS roi_assumed
FROM fact_campaign_week f
JOIN dim_campaign c ON c.campaign_id = f.campaign_id
CROSS JOIN fee
GROUP BY c.channel
ORDER BY cost_per_registration;

-- name: q11_web_funnel_by_device
SELECT device,
       SUM(sessions)                                                   AS sessions,
       SUM(registration_starts)                                        AS reg_starts,
       SUM(registration_completes)                                     AS reg_completes,
       ROUND(100.0 * SUM(registration_starts) / SUM(sessions), 2)      AS start_rate_pct,
       ROUND(100.0 * SUM(registration_completes) / SUM(registration_starts), 1) AS completion_rate_pct,
       ROUND(100.0 * SUM(engaged_sessions) / SUM(sessions), 1)         AS engagement_rate_pct
FROM fact_web_daily
GROUP BY device
ORDER BY sessions DESC;

-- name: q12_web_funnel_by_channel
SELECT channel_group,
       SUM(sessions)                                                   AS sessions,
       ROUND(100.0 * SUM(engaged_sessions) / SUM(sessions), 1)         AS engagement_rate_pct,
       SUM(registration_completes)                                     AS reg_completes,
       ROUND(100.0 * SUM(registration_completes) / SUM(sessions), 2)   AS session_to_reg_pct
FROM fact_web_daily
GROUP BY channel_group
ORDER BY session_to_reg_pct DESC;

-- name: q13_web_monthly_trend
SELECT SUBSTR(date, 1, 7)             AS month,
       SUM(sessions)                  AS sessions,
       SUM(registration_completes)    AS reg_completes,
       ROUND(100.0 * SUM(registration_completes) / SUM(sessions), 2) AS session_to_reg_pct
FROM fact_web_daily
GROUP BY SUBSTR(date, 1, 7)
ORDER BY month;

-- name: q14_nps_by_attendance
SELECT games_attended_last_season AS games_attended,
       COUNT(*)                                                         AS respondents,
       ROUND(100.0 * SUM(CASE WHEN nps_score >= 9 THEN 1 ELSE 0 END) / COUNT(*), 1) AS promoters_pct,
       ROUND(100.0 * SUM(CASE WHEN nps_score <= 6 THEN 1 ELSE 0 END) / COUNT(*), 1) AS detractors_pct,
       ROUND(100.0 * (SUM(CASE WHEN nps_score >= 9 THEN 1 ELSE 0 END) - SUM(CASE WHEN nps_score <= 6 THEN 1 ELSE 0 END)) / COUNT(*), 1) AS nps
FROM fact_survey
GROUP BY games_attended_last_season
ORDER BY games_attended;

-- name: q15_barriers_among_non_attenders
SELECT main_barrier,
       COUNT(*) AS respondents,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_survey WHERE games_attended_last_season = '0'), 1) AS pct_of_non_attenders
FROM fact_survey
WHERE games_attended_last_season = '0'
GROUP BY main_barrier
ORDER BY respondents DESC;

-- name: q16_ticketing_by_event_type
WITH ev AS (
    SELECT e.event_id, e.event_type, e.capacity,
           SUM(t.quantity)    AS tickets_issued,
           SUM(CASE WHEN t.ticket_type <> 'Complimentary' THEN t.quantity ELSE 0 END) AS paid_tickets,
           SUM(t.revenue_nzd) AS revenue
    FROM dim_event e
    JOIN fact_ticket_sales t ON t.event_id = e.event_id
    GROUP BY e.event_id, e.event_type, e.capacity
)
SELECT event_type,
       COUNT(*)                                                      AS events,
       SUM(tickets_issued)                                           AS tickets_issued,
       ROUND(100.0 * SUM(tickets_issued) / SUM(capacity), 1)         AS sell_through_pct,
       ROUND(SUM(revenue), 0)                                        AS revenue_nzd,
       ROUND(SUM(revenue) / SUM(paid_tickets), 2)                    AS avg_paid_ticket_nzd
FROM ev
GROUP BY event_type
ORDER BY revenue_nzd DESC;

-- name: q17_online_share_by_event_type
SELECT e.event_type,
       ROUND(100.0 * SUM(CASE WHEN t.sales_channel = 'Online' THEN t.quantity ELSE 0 END) / SUM(t.quantity), 1) AS online_share_pct
FROM fact_ticket_sales t
JOIN dim_event e ON e.event_id = t.event_id
GROUP BY e.event_type
ORDER BY online_share_pct DESC;

-- name: q18_budget_vs_actual_by_category
SELECT c.category_type,
       c.category_name,
       ROUND(SUM(f.budget_nzd), 0)                                    AS budget_nzd,
       ROUND(SUM(f.actual_nzd), 0)                                    AS actual_nzd,
       ROUND(SUM(f.actual_nzd) - SUM(f.budget_nzd), 0)                AS variance_nzd,
       ROUND(100.0 * (SUM(f.actual_nzd) - SUM(f.budget_nzd)) / NULLIF(SUM(f.budget_nzd), 0), 1) AS variance_pct,
       CASE WHEN c.category_type = 'Revenue'
            THEN CASE WHEN SUM(f.actual_nzd) >= SUM(f.budget_nzd) THEN 'Favourable' ELSE 'Unfavourable' END
            ELSE CASE WHEN SUM(f.actual_nzd) <= SUM(f.budget_nzd) THEN 'Favourable' ELSE 'Unfavourable' END
       END AS direction
FROM fact_finance_month f
JOIN dim_finance_category c ON c.category_id = f.category_id
GROUP BY c.category_type, c.category_name
ORDER BY c.category_type DESC, ABS(SUM(f.actual_nzd) - SUM(f.budget_nzd)) DESC;

-- name: q19_cumulative_net_result
WITH m AS (
    SELECT f.month,
           SUM(CASE WHEN c.category_type = 'Revenue' THEN f.budget_nzd ELSE -f.budget_nzd END) AS net_budget,
           SUM(CASE WHEN c.category_type = 'Revenue' THEN f.actual_nzd ELSE -f.actual_nzd END) AS net_actual
    FROM fact_finance_month f
    JOIN dim_finance_category c ON c.category_id = f.category_id
    GROUP BY f.month
)
SELECT month,
       ROUND(net_budget, 0) AS net_budget,
       ROUND(net_actual, 0) AS net_actual,
       ROUND(SUM(net_budget) OVER (ORDER BY month), 0) AS cumulative_budget,
       ROUND(SUM(net_actual) OVER (ORDER BY month), 0) AS cumulative_actual
FROM m
ORDER BY month;

-- name: q20_ticketing_reconciliation
-- Control check: finance ledger (category R4) vs ticket-sales detail, by month. Difference should be 0.
WITH t AS (
    SELECT SUBSTR(e.event_date, 1, 7) AS month, SUM(s.revenue_nzd) AS ticket_detail
    FROM fact_ticket_sales s
    JOIN dim_event e ON e.event_id = s.event_id
    GROUP BY SUBSTR(e.event_date, 1, 7)
)
SELECT f.month,
       ROUND(f.actual_nzd, 2)                             AS ledger_actual,
       ROUND(COALESCE(t.ticket_detail, 0), 2)             AS ticket_detail,
       ROUND(f.actual_nzd - COALESCE(t.ticket_detail, 0), 2) AS difference
FROM fact_finance_month f
LEFT JOIN t ON t.month = f.month
WHERE f.category_id = 'R4'
ORDER BY f.month;

-- name: q21_association_programme_counts_with_suppression
-- Small-cell rule: any association x programme x season count under 10 is flagged for suppression in shared reports.
SELECT r.association_code, a.region, g.programme_name, r.season,
       COUNT(*) AS registrations,
       CASE WHEN COUNT(*) < 10 THEN 1 ELSE 0 END AS suppress
FROM fact_registration r
JOIN dim_association a ON a.association_code = r.association_code
JOIN dim_programme g ON g.programme_id = r.programme_id
WHERE r.is_duplicate = 0
GROUP BY r.association_code, a.region, g.programme_name, r.season
ORDER BY r.association_code, g.programme_name, r.season;

-- name: q22_person_season_retention_flags
-- One row per trackable person per season, flagged 1 if they registered again the next season.
-- Loaded into Power BI so retention is a simple average (no complex DAX needed).
WITH p AS (
    SELECT person_key, season,
           MIN(programme_id)     AS programme_id,
           MIN(association_code) AS association_code,
           MIN(region)           AS region,
           MIN(age_band)         AS age_band
    FROM fact_registration
    WHERE person_key IS NOT NULL
    GROUP BY person_key, season
)
SELECT a.person_key, a.season, a.programme_id, a.association_code, a.region, a.age_band,
       CASE WHEN b.person_key IS NOT NULL THEN 1 ELSE 0 END AS returned_next_season
FROM p a
LEFT JOIN p b ON a.person_key = b.person_key AND b.season = a.season + 1
WHERE a.season < 2025;

-- name: q23_real_association_finance_summary
-- [REAL DATA, Charities Register annual returns. Not synthetic. Do not combine with any synthetic table.]
-- Surplus margin = (total income - total expenditure) / total income.
-- "Last 5" = each charity's five most recent filed returns. Pooled margin = total surplus / total income over those
-- five returns, which weights big years more than a simple average of yearly margins would.
-- Balance dates differ (30 Sep, 31 Dec, 31 Aug, 31 Mar), so compare the five-return figures, not a single calendar year.
WITH ranked AS (
    SELECT f.*, ROW_NUMBER() OVER (PARTITION BY f.charity_number ORDER BY f.year_end DESC) AS rn
    FROM fact_real_charity_return f
),
last5 AS (SELECT * FROM ranked WHERE rn <= 5)
SELECT c.charity_name,
       c.region,
       c.entity_type,
       COUNT(*)                                                               AS returns_used,
       MAX(CASE WHEN l.rn = 1 THEN l.year_end END)                            AS latest_year_end,
       MAX(CASE WHEN l.rn = 1 THEN l.total_income_nzd END)                    AS latest_income_nzd,
       MAX(CASE WHEN l.rn = 1 THEN l.total_expenditure_nzd END)               AS latest_expenditure_nzd,
       ROUND(100.0 * MAX(CASE WHEN l.rn = 1 THEN l.total_income_nzd - l.total_expenditure_nzd END)
             / MAX(CASE WHEN l.rn = 1 THEN l.total_income_nzd END), 1)        AS latest_margin_pct,
       ROUND(100.0 * SUM(l.total_income_nzd - l.total_expenditure_nzd) / SUM(l.total_income_nzd), 1) AS pooled_margin_last5_pct,
       SUM(CASE WHEN l.total_expenditure_nzd > l.total_income_nzd THEN 1 ELSE 0 END) AS deficit_years_in_last5,
       SUM(CASE WHEN l.check_status = 'checked' THEN 1 ELSE 0 END)            AS returns_checked,
       'real'                                                                 AS data_origin
FROM last5 l
JOIN dim_real_charity c ON c.charity_number = l.charity_number
GROUP BY c.charity_number, c.charity_name, c.region, c.entity_type
ORDER BY pooled_margin_last5_pct DESC;


-- name: q24_real_basketball_participation_trend
-- [REAL DATA: Sport NZ Active NZ survey + Stats NZ population. Not synthetic. Do not combine with any synthetic table.]
-- One row per population group, period and survey year. rate = share of ALL respondents who played basketball.
-- The survey asked young people (5-17) about the last 7 days and adults (18+) about the last 12 months AND the last 7 days;
-- only like-for-like periods belong on one axis (young people 7 days vs adults 7 days).
-- Estimated players = rate x population (rate and interval limits too), rounded to the nearest thousand, ONLY where Stats NZ has a population for that year:
-- the file holds 2018 and 2023 only, so other years show NULL, never an interpolated number.
-- Age assumption: the 15-19 band is split 60/40 to get 15-17 (3 of 5 single years), as if ages were evenly spread.
-- Young people 5-17 = ages 5-9 + 10-14 + 0.6 x 15-19. Adults 18+ = total - (0-4 + 5-9 + 10-14 + 0.6 x 15-19).
-- Intervals use the unweighted survey base, so they are narrower than the survey's own; treat them as a floor on the uncertainty.
-- Survey year is the fieldwork year; population is as at 30 June of the same year.
WITH pop AS (
    SELECT year,
           SUM(CASE WHEN age_group = 'total' THEN population END)                             AS total_pop,
           SUM(CASE WHEN age_group = '0-4'   THEN population END)                             AS p0_4,
           SUM(CASE WHEN age_group = '5-9'   THEN population END)                             AS p5_9,
           SUM(CASE WHEN age_group = '10-14' THEN population END)                             AS p10_14,
           SUM(CASE WHEN age_group = '15-19' THEN population END)                             AS p15_19
    FROM fact_real_population
    WHERE region = 'New Zealand' AND sex = 'Total'
    GROUP BY year
),
pop2 AS (
    SELECT year,
           p5_9 + p10_14 + 0.6 * p15_19                                   AS pop_5_17,
           total_pop - (p0_4 + p5_9 + p10_14 + 0.6 * p15_19)              AS pop_18_plus
    FROM pop
)
SELECT r.population_group,
       r.period,
       r.year,
       r.rate,
       r.ci95_low,
       r.ci95_high,
       r.unweighted_base,
       CASE r.population_group WHEN 'young_people_5_17' THEN p.pop_5_17 ELSE p.pop_18_plus END                    AS population_estimate,
       ROUND(r.rate * CASE r.population_group WHEN 'young_people_5_17' THEN p.pop_5_17 ELSE p.pop_18_plus END / 1000.0, 0) * 1000 AS est_players,
       ROUND(r.ci95_low * CASE r.population_group WHEN 'young_people_5_17' THEN p.pop_5_17 ELSE p.pop_18_plus END / 1000.0, 0) * 1000 AS est_players_low,
       ROUND(r.ci95_high * CASE r.population_group WHEN 'young_people_5_17' THEN p.pop_5_17 ELSE p.pop_18_plus END / 1000.0, 0) * 1000 AS est_players_high,
       CASE WHEN p.year IS NULL THEN 'no matching Stats NZ population year' ELSE 'rate x Stats NZ population; 15-19 split 60/40' END AS players_basis,
       'real' AS data_origin
FROM fact_real_active_nz_rate r
LEFT JOIN pop2 p ON p.year = r.year
WHERE r.activity = 'Basketball'
ORDER BY r.population_group, r.period, r.year;


-- name: q25_real_team_ball_sport_rank_2023
-- [REAL DATA: Sport NZ Active NZ survey. Not synthetic.]
-- Rank of basketball among ten team ball sports that appear in BOTH the young-people and adult tables
-- (football, basketball, netball, rugby, touch, rugby league, cricket, hockey, volleyball, softball). The list is our choice,
-- so the rank is "among these ten", not among all sports. Rates are published rounded to 0.1 percentage point, so ties are
-- real ties (RANK gives tied sports the same rank), and intervals overlap for neighbours: read ranks as approximate.
SELECT population_group,
       period,
       RANK() OVER (PARTITION BY population_group, period ORDER BY rate DESC) AS rank_among_ten,
       activity,
       rate,
       ci95_low,
       ci95_high,
       unweighted_base,
       'real' AS data_origin
FROM fact_real_active_nz_rate
WHERE year = 2023 AND is_team_ball_sport = 1 AND rate IS NOT NULL
ORDER BY population_group, period, rank_among_ten, activity;


-- name: q26_real_basketball_player_profile_2023
-- [REAL DATA: Sport NZ Active NZ survey. Not synthetic.]
-- Who the people who played basketball are, 2023: share of PLAYERS in each gender, age group and Regional Sports Trust.
-- This is a profile, not a participation rate: the workbook has no all-respondents column, so "what share of Wellington
-- adults play basketball" cannot be answered from it. Roll-up rows (NET rows and the Auckland combined row) are excluded
-- so rows within a dimension add up to about 100%. Adult bases are small (142 players): look at base_note and be careful.
SELECT population_group,
       dimension,
       category,
       share,
       unweighted_base,
       base_note,
       'real' AS data_origin
FROM fact_real_active_nz_profile
WHERE year = 2023 AND is_rollup = 0 AND share IS NOT NULL
ORDER BY population_group, dimension, share DESC;
