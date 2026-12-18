# Data dictionary

Generated from the live schema by `src/make_data_dictionary.py`. Every table below is in `db/insights.sqlite`.
All data is **synthetic** unless a row's `data_origin` says `real`.

## dim_association

Association lookup. Synthetic codes and names; regions are real NZ regions.

| Column | Type | Key | Description |
|---|---|---|---|
| association_code | TEXT | PK | Association identifier (synthetic, ASSOC-nn). |
| association_name | TEXT |  | Display name (synthetic). |
| region | TEXT |  | NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island. |

## dim_campaign

Campaign attributes. Synthetic unless data_origin = 'real'.

| Column | Type | Key | Description |
|---|---|---|---|
| campaign_id | TEXT | PK | Campaign identifier. |
| campaign_name | TEXT |  | Campaign display name. |
| channel | TEXT |  | Marketing channel. |
| audience | TEXT |  | Target audience segment. |
| objective | TEXT |  | Registration or Re-engagement. |
| start_date | TEXT |  | Campaign start date. |
| end_date | TEXT |  | Campaign end date. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## dim_dq_rule

The 14 data-quality rules: what each checks, how severe it is, and whether the fix is automatic.

| Column | Type | Key | Description |
|---|---|---|---|
| rule_id | TEXT | PK | Rule identifier DQ01-DQ14. |
| rule_name | TEXT |  | Short rule name. |
| severity | TEXT |  | blocking / major / minor. |
| auto_fixable | INTEGER |  | 1 if the pipeline fixes it automatically, 0 if the association must correct the record. |
| description | TEXT |  | Plain-English description of the rule. |

## dim_event

Events with capacity (ticketing).

| Column | Type | Key | Description |
|---|---|---|---|
| event_id | TEXT | PK | Event identifier. |
| event_name | TEXT |  | Event display name. |
| event_type | TEXT |  | Event type. |
| venue_region | TEXT |  | Region where the event was held. |
| event_date | TEXT |  | Event date. |
| capacity | INTEGER |  | Venue capacity for the event. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## dim_finance_category

Chart of revenue and expense categories (simplified).

| Column | Type | Key | Description |
|---|---|---|---|
| category_id | TEXT | PK | Finance category id (R = revenue, E = expense). |
| category_name | TEXT |  | Finance category name. |
| category_type | TEXT |  | Revenue or Expense. |

## dim_programme

Programme lookup with eligible age range and standard fee (used by validation rules DQ07 and DQ14).

| Column | Type | Key | Description |
|---|---|---|---|
| programme_id | INTEGER | PK | Programme identifier. |
| programme_name | TEXT |  | Programme name. |
| min_age | INTEGER |  | Youngest eligible age at season. |
| max_age | INTEGER |  | Oldest eligible age at season. |
| standard_fee_nzd | REAL |  | Standard programme fee in NZD. |

## dim_real_charity

REAL DATA. Regional basketball charities whose annual returns were read from the public Charities Register. Not linked to any synthetic table.

| Column | Type | Key | Description |
|---|---|---|---|
| charity_number | TEXT | PK | Charities Register number (CCnnnnn). |
| charity_name | TEXT |  | Registered charity name. |
| region | TEXT |  | NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island. |
| entity_type | TEXT |  | Incorporated society or Limited company. |
| register_url | TEXT |  | Public Charities Register page the figures were read from. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## dq_issue

One row per record per rule broken. A record can appear several times.

| Column | Type | Key | Description |
|---|---|---|---|
| registration_id | TEXT | PK | Unique id of the registration record in the export. |
| rule_id | TEXT | PK | Rule identifier DQ01-DQ14. |
| severity | TEXT |  | blocking / major / minor. |
| detail | TEXT |  | Extra context, e.g. which record a duplicate copies. |

## fact_campaign_week

Weekly campaign results: impressions, clicks, attributed registrations and spend.

| Column | Type | Key | Description |
|---|---|---|---|
| campaign_id | TEXT | PK | Campaign identifier. |
| week_start | TEXT | PK | Monday of the reporting week. |
| impressions | INTEGER |  | Impressions or people reached. |
| clicks | INTEGER |  | Clicks or link/QR visits. |
| conversions | INTEGER |  | Registrations attributed to the campaign. |
| spend_nzd | REAL |  | Spend in NZD (includes a small staff-time allowance for owned channels). |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_finance_month

Monthly budget and actual by category, calendar 2025, NZD.

| Column | Type | Key | Description |
|---|---|---|---|
| month | TEXT | PK | Month, YYYY-MM. |
| category_id | TEXT | PK | Finance category id (R = revenue, E = expense). |
| budget_nzd | REAL |  | Budgeted amount, NZD. |
| actual_nzd | REAL |  | Actual amount, NZD. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_real_active_nz_profile

REAL DATA. Active NZ survey: who the people who played basketball are (share of PLAYERS by gender, age group and Regional Sports Trust). A profile, not a participation rate. Roll-up rows are flagged and must not be summed with their parts.

| Column | Type | Key | Description |
|---|---|---|---|
| population_group | TEXT | PK | young_people_5_17 or adults_18_plus (Active NZ survey populations). |
| dimension | TEXT | PK | Profile block: region_rst (Regional Sports Trust), age or gender. |
| category | TEXT | PK | Category within the profile block (e.g. Male, 12 to 14 years, Sport Wellington). |
| is_rollup | INTEGER |  | 1 for NET rows and the Auckland combined row (Aktive / Auckland combined): they add up other rows, so never sum them with their parts. |
| year | INTEGER | PK | Calendar year: survey year (2017-2023, no 2020) in the Active NZ tables; 30 June reference year in the Stats NZ population table. |
| share | REAL |  | Share of basketball PLAYERS (0 to 1) in this category. Not a participation rate. |
| unweighted_base | INTEGER |  | Number of survey respondents behind the figure (unweighted). Under 100 is small and under 30 very small, per Sport NZ. |
| base_note | TEXT |  | 'small (<100)' or 'very small (<30)' when the number of players behind the share is low; blank otherwise. |
| source_sheet | TEXT |  | Sheet of the Active NZ workbook the figure came from. |
| source_cell | TEXT |  | Exact cell of the Active NZ workbook the figure came from. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_real_active_nz_rate

REAL DATA. Sport NZ Active NZ survey: share of ALL respondents who did basketball or one of nine other team ball sports, by survey year 2017-2023 (no 2020). Young people 5-17: last 7 days. Adults 18+: last 12 months and last 7 days. Every row cites its workbook cell. Survey estimates, rounded to 0.1 point.

| Column | Type | Key | Description |
|---|---|---|---|
| population_group | TEXT | PK | young_people_5_17 or adults_18_plus (Active NZ survey populations). |
| period | TEXT | PK | Time window the survey question asked about: last_7_days or last_12_months. |
| activity | TEXT | PK | Sport or activity name, standardised across the young-people and adult tables (e.g. Basketball covers 'Basketball or Mini-ball' for young people). |
| year | INTEGER | PK | Calendar year: survey year (2017-2023, no 2020) in the Active NZ tables; 30 June reference year in the Stats NZ population table. |
| rate | REAL |  | Share of ALL respondents (0 to 1) who did the activity in the period. NULL where the workbook shows '-' or '*' (not asked or too few answers). |
| unweighted_base | INTEGER |  | Number of survey respondents behind the figure (unweighted). Under 100 is small and under 30 very small, per Sport NZ. |
| ci95_low | REAL |  | Approximate lower 95% limit for the rate: rate -/+ 1.96 x sqrt(rate x (1 - rate) / unweighted base). Ignores survey weighting, so it is a floor on the real uncertainty. |
| ci95_high | REAL |  | Approximate upper 95% limit for the rate (see ci95_low). |
| is_team_ball_sport | INTEGER |  | 1 if the activity is one of the ten team ball sports used for the like-for-like rank (our choice, not Sport NZ's). |
| source_sheet | TEXT |  | Sheet of the Active NZ workbook the figure came from. |
| source_cell | TEXT |  | Exact cell of the Active NZ workbook the figure came from. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_real_charity_return

REAL DATA. One row per annual return: total income and total expenditure, NZD, as shown on the Charities Register page. Unfiled years are left out.

| Column | Type | Key | Description |
|---|---|---|---|
| charity_number | TEXT | PK | Charities Register number (CCnnnnn). |
| year_end | TEXT | PK | Balance date the annual return covers, YYYY-MM-DD. |
| total_income_nzd | REAL |  | Total income (gross income) on the annual return, NZD. |
| total_expenditure_nzd | REAL |  | Total expenditure on the annual return, NZD. |
| retrieved_on | TEXT |  | Date of the register page copy the figures were read from. |
| check_status | TEXT |  | not_checked until the row is compared with the live register page, then checked. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_real_population

REAL DATA. Stats NZ estimated resident population at 30 June by region, age group and sex. Only 1996, 2001, 2006, 2013, 2018, 2023, 2024 and 2025 are in the file; 2025 is provisional. Aggregate age groups (0-14, 15-39, 40-64, 65-*, total) sit alongside the five-year bands: never add them together.

| Column | Type | Key | Description |
|---|---|---|---|
| year | INTEGER | PK | Calendar year: survey year (2017-2023, no 2020) in the Active NZ tables; 30 June reference year in the Stats NZ population table. |
| region | TEXT | PK | NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island. |
| region_code | TEXT |  | Stats NZ region code. |
| age_group | TEXT | PK | Stats NZ age group: five-year bands, plus aggregates 0-14, 15-39, 40-64, 65-* and total (do not add bands and aggregates together). |
| sex | TEXT | PK | Male, Female or Total. |
| population | INTEGER |  | Estimated resident population (people) at 30 June. |
| is_provisional | INTEGER |  | 1 for the latest year in the Stats NZ file (2025), which Stats NZ publishes as provisional. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_registration

One row per registration record after cleaning. Duplicates are KEPT but flagged (is_duplicate = 1) so reports can show raw versus unique counts. Holds no names, emails or dates of birth.

| Column | Type | Key | Description |
|---|---|---|---|
| registration_id | TEXT | PK | Unique id of the registration record in the export. |
| association_code | TEXT | FK to dim_association.association_code | Association identifier (synthetic, ASSOC-nn). |
| season | INTEGER |  | Season (calendar year). |
| programme_id | INTEGER | FK to dim_programme.programme_id | Programme identifier. |
| person_key | TEXT |  | Salted-hash pseudonymous key from name + date of birth. NULL if DOB unusable or the row is a surplus duplicate. |
| age_at_season | REAL |  | Season year minus birth year. NULL where DOB is missing, impossible or fails the programme age check. |
| age_band | TEXT |  | Age band derived from age_at_season ('Unknown' when not usable). |
| gender | TEXT |  | Standardised gender value. |
| region | TEXT |  | NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island. |
| registration_date | TEXT |  | Date the registration was made (text, ISO). |
| fee_paid_nzd | REAL |  | Fee recorded as paid, NZD. |
| status | TEXT |  | Registration status: Active, Withdrawn or Pending. |
| marketing_consent | TEXT |  | Y / N / Unknown (blank in source is treated as Unknown, i.e. no consent). |
| is_duplicate | INTEGER |  | 1 if this row is a surplus duplicate of an earlier registration (excluded from unique counts). |
| contactable | INTEGER |  | 1 if consent = Y, email valid and not a surplus duplicate: the audience a CRM campaign could reach. |
| include_in_age_analysis | INTEGER |  | 1 if DOB is valid and consistent with the programme age range. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_survey

Fan survey responses (voice-of-the-fan style). One row per respondent; no identifying fields.

| Column | Type | Key | Description |
|---|---|---|---|
| respondent_id | TEXT | PK | Anonymous respondent id. |
| survey_date | TEXT |  | Date of response. |
| region | TEXT |  | NZ region. In fact_registration this is the association's region (authoritative for geography). In fact_real_population it is the Stats NZ region, or the aggregates New Zealand, North Island and South Island. |
| age_band | TEXT |  | Age band derived from age_at_season ('Unknown' when not usable). |
| games_attended_last_season | TEXT |  | 0, 1-2, 3-5 or 6+. |
| ticket_type | TEXT |  | General / Student / Family / Complimentary (or 'No ticket' in survey). |
| nps_score | INTEGER |  | 0-10 likelihood to recommend. Promoter 9-10, detractor 0-6, NPS = %promoters - %detractors. |
| main_barrier | TEXT |  | Main barrier to attending more games. |
| preferred_channel | TEXT |  | Preferred channel for communication. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_ticket_sales

Ticket lines by event, ticket type and sales channel.

| Column | Type | Key | Description |
|---|---|---|---|
| event_id | TEXT | PK | Event identifier. |
| ticket_type | TEXT | PK | General / Student / Family / Complimentary (or 'No ticket' in survey). |
| sales_channel | TEXT | PK | Online or Door. |
| quantity | INTEGER |  | Tickets sold. |
| unit_price_nzd | REAL |  | Price per ticket, NZD. |
| revenue_nzd | REAL |  | quantity x unit price. |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |

## fact_web_daily

GA4-style daily web export by channel group and device. Not reconciled to registrations by design.

| Column | Type | Key | Description |
|---|---|---|---|
| date | TEXT | PK | Calendar date. |
| channel_group | TEXT | PK | GA4-style default channel group. |
| device | TEXT | PK | desktop / mobile / tablet. |
| sessions | INTEGER |  | Sessions. |
| engaged_sessions | INTEGER |  | Engaged sessions (GA4 definition). |
| active_users | INTEGER |  | Active users. |
| registration_starts | INTEGER |  | Registration form started (key event). |
| registration_completes | INTEGER |  | Registration completed (key event). |
| data_origin | TEXT |  | 'synthetic' or 'real'. Present on every fact and campaign/event table so origins are never mixed up. |
