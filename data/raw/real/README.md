# Real data inputs

Findings from the synthetic data show **method**. Findings from the files below are **genuine** public data. Real tables are kept separate from synthetic tables (no joins, `data_origin = 'real'`) and are never combined with synthetic numbers in one figure.

Every source is recorded in `docs/source_register.csv` (provider, URL, date accessed, licence/terms). **Aggregates only: no personal data is stored in this repository.**

## 1. Sport NZ Active NZ participation tables (LOADED, national figures only)
Source: [Sports and Activities tables 2023](https://sportnz.org.nz/media/su2m0iqt/sports-and-activities-tables-active-nz-2023-final.xlsx) (Sport NZ; fieldwork by Verian, 5 Jan 2017 to 4 Jan 2024; 128,353 adults and 31,127 young people). Download it to `data/raw/real/active_nz_2023_sports_activities.xlsx`, then run `python src/real_active_nz.py`.
- The workbook is **git-ignored** (it carries a Verian "confidential and proprietary" notice). What is committed is `active_nz_rates_extract.csv` and `active_nz_profile_extract.csv`: derived aggregates, each row citing its workbook cell. `python run_all.py` needs only those two CSVs, not the workbook.
- **Rates** (share of all respondents): basketball and nine other team ball sports, 2017-2019 and 2021-2023 (no 2020 survey). Young people 5-17 are asked about the last 7 days; adults about the last 12 months and the last 7 days.
- **Profile** (make-up of basketball players by gender, age group and Regional Sports Trust). This is not a participation rate by region: the workbook has no all-respondents column to divide by. For regional rates, the Main Data Tables or regional tables would be needed.
- Small samples: under 100 is small and under 30 very small (Sport NZ). Adult basketball players in 2023: 142 respondents.
- Reuse: confirm with Policy@sportnz.org.nz and acknowledge Sport NZ and Verian.

### Stats NZ population (LOADED)
`stats_nz_erp_region_age_sex.csv` is the figure.nz export of Stats NZ's subnational population estimates at 30 June (2025 boundaries). It contains only 1996, 2001, 2006, 2013, 2018, 2023, 2024 and 2025 (2025 provisional), so only survey years 2018 and 2023 can be paired with a population. Check the licence on the dataset page before publishing.

## 2. Optional inputs (not included in this repository)
The pipeline can pick up your own aggregate weekly campaign numbers (`campaign_weekly_real.csv`, from `campaign_weekly_real_TEMPLATE.csv`) and a GA4 export (`ga4_*.csv`). Both are git-ignored and are **not** part of this published project. If you use them: aggregates only (reach, clicks, applications, spend), no names, emails or applicant details, and check you are allowed to share the numbers before publishing.

## 3. Association financials from the Charities Register (LOADED, not yet verified)
`charities_returns_real.csv` holds total income and total expenditure for 8 regional basketball charities (77 annual returns), read from their public Charities Register pages on 2026-12-12 (three pages were stored copies from 2026-10-13 to 2026-10-16). Every row says `check_status = not_checked`. To verify, open each charity's `register_url`, compare the rows, then change those rows to `checked` and run `python run_all.py`; the build prints how many rows are still unchecked, and q23 has a `returns_checked` column. Treat these figures as indicative until they are checked.

Left out on purpose: Basketball Auckland Incorporated (CC33703, de-registered 2020 and re-registered 2025, so its returns have a gap) and Hawkes Bay Basketball Foundation (CC39392, a foundation rather than an association). Years marked 'to be filed' are left out, never entered as 0. Marlborough changed its balance date, so its years end 31 March. Some returns before 2016 sit on page 2 of each register page and were not read.

## Rules
- Never commit personal data. Never present synthetic rows as real.
