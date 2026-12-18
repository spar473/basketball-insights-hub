# KPI definitions

One definition per KPI, written down once, used by SQL, Excel and Power BI. If two reports disagree, this is the tiebreaker.
All values in the repo come from synthetic data unless `data_origin = 'real'`.

| KPI | Definition | Where calculated | Caveats |
|---|---|---|---|
| **Unique registrations** | Registration records with `is_duplicate = 0` for the season | SQL q01; Excel `KPI_Summary!B7`; Power BI `[Unique Registrations]` | A registration is not a person: one person may hold two registrations in different programmes. |
| **Raw rows** | All rows in the export before de-duplication | SQL q01 | Headline numbers taken from an unchecked export use this. |
| **Overstatement %** | Raw rows ÷ unique registrations − 1 | SQL q01 (`overstatement_pct`) | Not the same as the share of rows that are duplicates (`duplicate_share_of_rows_pct`). |
| **Year-on-year growth** | Unique registrations this season ÷ prior season − 1 | SQL q02 | Depends on consistent de-duplication across seasons. |
| **Retention %** | Of trackable people in season S, the share also registered in S+1 | SQL q04, q05, q22 | Only people with a usable `person_key`. Coverage is shown in q06 (about 90%). 2025 cannot be measured yet (no 2026 season). |
| **Trackable share** | Rows with a non-null `person_key` ÷ all rows | SQL q06 | Missing or impossible DOB makes a person untrackable. |
| **Contactable %** | `contactable = 1` ÷ unique registrations. Contactable = consent Y + valid email + not a surplus duplicate | SQL q09 | Blank consent is treated as **no** consent. |
| **% records with serious issue** | Records with at least one `blocking` or `major` data-quality issue ÷ records, per association and season | SQL q07 | Minor, auto-fixable issues are excluded. |
| **CTR** | Clicks ÷ impressions | SQL q10 | Impressions mean different things by channel (sends, reach, students). Compare within a channel more than across. |
| **Click-to-registration %** | Attributed registrations ÷ clicks | SQL q10 | Platform-attributed, not verified against the registration platform. |
| **Cost per registration** | Spend ÷ attributed registrations | SQL q10; Excel `Campaigns` | Owned channels carry only a small staff-time allowance. |
| **ROI (assumed)** | (Registrations × assumed value − spend) ÷ spend | SQL q10; Excel `Campaigns!B3` is the input | **Assumption:** value per registration = mean 2025 fee paid. Not a margin and not a real BBNZ figure. |
| **Web start rate** | Registration starts ÷ sessions | SQL q11, q12 | GA4-style key events; not reconciled to registrations. |
| **Web completion rate** | Registration completes ÷ registration starts | SQL q11 | |
| **Engagement rate** | Engaged sessions ÷ sessions | SQL q11, q12 | GA4 definition. |
| **NPS** | % promoters (9-10) − % detractors (0-6), on a −100 to +100 scale | SQL q14 | Small groups: 80 to 230 respondents each; treat differences below about 10 points with caution. |
| **Sell-through %** | Tickets issued (incl. complimentary) ÷ capacity | SQL q16 | |
| **Average paid ticket** | Revenue ÷ paid (non-complimentary) tickets | SQL q16 | |
| **Variance** | Actual − budget | SQL q18; Excel `Finance_Variance` | |
| **Favourable / unfavourable** | Revenue: actual ≥ budget is favourable. Expense: actual ≤ budget is favourable | SQL q18 | Sign convention is deliberate: keep it identical in every report. |
| **Net result** | Total revenue − total expenses | SQL q19 | Calendar 2025, synthetic ledger. |
| **Ledger reconciliation difference** | Finance ledger ticketing actual − sum of ticket-sales detail, by month | SQL q20 | Should be 0.00 every month. |
| **Small-number suppression** | Association × programme × season counts below 10 are flagged `suppress = 1` and not shown in shared reports | SQL q21 | Protects individuals in small groups. |

## Rules for changing a definition
1. Change it here first, with a date and reason.
2. Update SQL, then Excel, then Power BI.
3. Re-run `python run_all.py` and the Power BI reconciliation checks.
