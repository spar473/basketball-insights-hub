-- Basketball Insights Hub: analytic schema (SQLite).
-- Small relational model rather than a heavyweight star schema: a few dimensions,
-- one fact table per business process. Every fact table carries data_origin so
-- synthetic and real rows can never be confused in a report.
-- The analytic database holds NO names, emails or dates of birth.

PRAGMA foreign_keys = ON;

CREATE TABLE dim_association (
    association_code  TEXT PRIMARY KEY,
    association_name  TEXT NOT NULL,
    region            TEXT NOT NULL
);

CREATE TABLE dim_programme (
    programme_id      INTEGER PRIMARY KEY,
    programme_name    TEXT NOT NULL,
    min_age           INTEGER NOT NULL,
    max_age           INTEGER NOT NULL,
    standard_fee_nzd  REAL NOT NULL
);

CREATE TABLE fact_registration (
    registration_id          TEXT PRIMARY KEY,
    association_code         TEXT NOT NULL REFERENCES dim_association(association_code),
    season                   INTEGER NOT NULL,
    programme_id             INTEGER NOT NULL REFERENCES dim_programme(programme_id),
    person_key               TEXT,               -- salted hash; NULL when DOB unusable or row is a surplus duplicate
    age_at_season            REAL,
    age_band                 TEXT NOT NULL,
    gender                   TEXT NOT NULL,
    region                   TEXT NOT NULL,      -- association region (authoritative)
    registration_date        TEXT,
    fee_paid_nzd             REAL,
    status                   TEXT NOT NULL,
    marketing_consent        TEXT NOT NULL CHECK (marketing_consent IN ('Y','N','Unknown')),
    is_duplicate             INTEGER NOT NULL CHECK (is_duplicate IN (0,1)),
    contactable              INTEGER NOT NULL CHECK (contactable IN (0,1)),  -- consent = Y, valid email, not a surplus duplicate
    include_in_age_analysis  INTEGER NOT NULL CHECK (include_in_age_analysis IN (0,1)),
    data_origin              TEXT NOT NULL
);
CREATE INDEX ix_reg_season_assoc ON fact_registration(season, association_code);
CREATE INDEX ix_reg_person ON fact_registration(person_key, season);

CREATE TABLE dim_dq_rule (
    rule_id        TEXT PRIMARY KEY,
    rule_name      TEXT NOT NULL,
    severity       TEXT NOT NULL,
    auto_fixable   INTEGER NOT NULL,
    description    TEXT NOT NULL
);

CREATE TABLE dq_issue (
    registration_id  TEXT NOT NULL REFERENCES fact_registration(registration_id),
    rule_id          TEXT NOT NULL REFERENCES dim_dq_rule(rule_id),
    severity         TEXT NOT NULL,
    detail           TEXT,
    PRIMARY KEY (registration_id, rule_id)
);

CREATE TABLE dim_campaign (
    campaign_id    TEXT PRIMARY KEY,
    campaign_name  TEXT NOT NULL,
    channel        TEXT NOT NULL,
    audience       TEXT NOT NULL,
    objective      TEXT NOT NULL,
    start_date     TEXT NOT NULL,
    end_date       TEXT NOT NULL,
    data_origin    TEXT NOT NULL
);

CREATE TABLE fact_campaign_week (
    campaign_id   TEXT NOT NULL REFERENCES dim_campaign(campaign_id),
    week_start    TEXT NOT NULL,
    impressions   INTEGER NOT NULL,
    clicks        INTEGER NOT NULL,
    conversions   INTEGER NOT NULL,
    spend_nzd     REAL NOT NULL,
    data_origin   TEXT NOT NULL,
    PRIMARY KEY (campaign_id, week_start)
);

CREATE TABLE fact_web_daily (
    date                    TEXT NOT NULL,
    channel_group           TEXT NOT NULL,
    device                  TEXT NOT NULL,
    sessions                INTEGER NOT NULL,
    engaged_sessions        INTEGER NOT NULL,
    active_users            INTEGER NOT NULL,
    registration_starts     INTEGER NOT NULL,
    registration_completes  INTEGER NOT NULL,
    data_origin             TEXT NOT NULL,
    PRIMARY KEY (date, channel_group, device)
);

CREATE TABLE dim_event (
    event_id      TEXT PRIMARY KEY,
    event_name    TEXT NOT NULL,
    event_type    TEXT NOT NULL,
    venue_region  TEXT NOT NULL,
    event_date    TEXT NOT NULL,
    capacity      INTEGER NOT NULL,
    data_origin   TEXT NOT NULL
);

CREATE TABLE fact_ticket_sales (
    event_id         TEXT NOT NULL REFERENCES dim_event(event_id),
    ticket_type      TEXT NOT NULL,
    sales_channel    TEXT NOT NULL,
    quantity         INTEGER NOT NULL,
    unit_price_nzd   REAL NOT NULL,
    revenue_nzd      REAL NOT NULL,
    data_origin      TEXT NOT NULL,
    PRIMARY KEY (event_id, ticket_type, sales_channel)
);

CREATE TABLE fact_survey (
    respondent_id               TEXT PRIMARY KEY,
    survey_date                 TEXT NOT NULL,
    region                      TEXT NOT NULL,
    age_band                    TEXT NOT NULL,
    games_attended_last_season  TEXT NOT NULL,
    ticket_type                 TEXT NOT NULL,
    nps_score                   INTEGER NOT NULL CHECK (nps_score BETWEEN 0 AND 10),
    main_barrier                TEXT NOT NULL,
    preferred_channel           TEXT NOT NULL,
    data_origin                 TEXT NOT NULL
);

CREATE TABLE dim_finance_category (
    category_id    TEXT PRIMARY KEY,
    category_name  TEXT NOT NULL,
    category_type  TEXT NOT NULL CHECK (category_type IN ('Revenue','Expense'))
);

CREATE TABLE fact_finance_month (
    month          TEXT NOT NULL,                -- YYYY-MM
    category_id    TEXT NOT NULL REFERENCES dim_finance_category(category_id),
    budget_nzd     REAL NOT NULL,
    actual_nzd     REAL NOT NULL,
    data_origin    TEXT NOT NULL,
    PRIMARY KEY (month, category_id)
);

-- REAL-data layer (Charities Register annual returns). Kept apart from the synthetic tables on purpose:
-- never join these to registration or finance_month, and every row must say data_origin = 'real'.
CREATE TABLE dim_real_charity (
    charity_number  TEXT PRIMARY KEY,            -- CCnnnnn, Charities Register number
    charity_name    TEXT NOT NULL,
    region          TEXT NOT NULL,
    entity_type     TEXT NOT NULL,               -- Incorporated society / Limited company
    register_url    TEXT NOT NULL,
    data_origin     TEXT NOT NULL CHECK (data_origin = 'real')
);

CREATE TABLE fact_real_charity_return (
    charity_number         TEXT NOT NULL REFERENCES dim_real_charity(charity_number),
    year_end               TEXT NOT NULL,        -- balance date of the return, YYYY-MM-DD
    total_income_nzd       REAL NOT NULL,
    total_expenditure_nzd  REAL NOT NULL,
    retrieved_on           TEXT NOT NULL,        -- date of the register page copy the figures were read from
    check_status           TEXT NOT NULL CHECK (check_status IN ('not_checked', 'checked')),
    data_origin            TEXT NOT NULL CHECK (data_origin = 'real'),
    PRIMARY KEY (charity_number, year_end)
);

-- REAL-data layer (Sport NZ Active NZ 2023 survey tables + Stats NZ population estimates). Same rule as above:
-- never join to the synthetic tables, never combine a real figure with a synthetic one.
CREATE TABLE fact_real_active_nz_rate (
    population_group  TEXT NOT NULL CHECK (population_group IN ('young_people_5_17','adults_18_plus')),
    period            TEXT NOT NULL CHECK (period IN ('last_7_days','last_12_months')),
    activity          TEXT NOT NULL,
    year              INTEGER NOT NULL,          -- survey year; no 2020 survey
    rate              REAL,                      -- share of ALL respondents (0-1); NULL where the workbook has '-' or '*'
    unweighted_base   INTEGER,
    ci95_low          REAL,
    ci95_high         REAL,
    is_team_ball_sport INTEGER NOT NULL,
    source_sheet      TEXT NOT NULL,
    source_cell       TEXT NOT NULL,
    data_origin       TEXT NOT NULL CHECK (data_origin = 'real'),
    PRIMARY KEY (population_group, period, activity, year)
);

CREATE TABLE fact_real_active_nz_profile (
    population_group  TEXT NOT NULL,
    dimension         TEXT NOT NULL CHECK (dimension IN ('region_rst','age','gender')),
    category          TEXT NOT NULL,
    is_rollup         INTEGER NOT NULL,          -- 1 = NET row or Auckland combined: adds up other rows, never sum with them
    year              INTEGER NOT NULL,
    share             REAL,                      -- share of BASKETBALL PLAYERS in this category (a profile, not a participation rate)
    unweighted_base   INTEGER,
    base_note         TEXT,
    source_sheet      TEXT NOT NULL,
    source_cell       TEXT NOT NULL,
    data_origin       TEXT NOT NULL CHECK (data_origin = 'real'),
    PRIMARY KEY (population_group, dimension, category, year)
);

CREATE TABLE fact_real_population (
    year            INTEGER NOT NULL,            -- as at 30 June; only 1996, 2001, 2006, 2013, 2018, 2023, 2024, 2025 are in the file
    region          TEXT NOT NULL,
    region_code     TEXT,
    age_group       TEXT NOT NULL,
    sex             TEXT NOT NULL CHECK (sex IN ('Male','Female','Total')),
    population      INTEGER NOT NULL,
    is_provisional  INTEGER NOT NULL,
    data_origin     TEXT NOT NULL CHECK (data_origin = 'real'),
    PRIMARY KEY (year, region, age_group, sex)
);
