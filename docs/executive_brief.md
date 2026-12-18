# Executive brief

> **ILLUSTRATIVE.** Sections marked *(synthetic)* use fictional data to show the method and the format. They are not Basketball New Zealand results. Sections marked **[REAL]** use genuine public data (Sport NZ Active NZ survey, Stats NZ) and are never mixed with the synthetic figures.

**To:** Chief Financial Officer / Senior Leadership Team (hypothetical)
**From:** Data & Insights (portfolio prototype)
**Decision needed:** Where to put attention and budget next season: registration data quality, mobile registration, and channel mix.

## The headline
Participation is growing, but headline numbers are inflated and several budget lines are off track. Three actions would improve both the accuracy and the return of our spend.

## Three findings *(synthetic)*
1. **Registrations grew 25.6% to 9,559 in 2025, but an unchecked export reports 9,895: 3.5% too high.** Duplicate registrations (same person entered twice, or at two associations) caused it. About 15% of 2025 records have a serious data problem; the two worst associations are above 30%.
2. **Mobile is 57% of web sessions but completes registration 52% of the time versus 72% on desktop.** If mobile matched desktop, the 2025 data implies about 4,500 more completed registrations (+18%). *Assumption: same people, same intent. This is an upper bound, not a forecast.*
3. **Two channels took 66% of campaign spend but delivered 29% of attributed registrations.** Cost per registration was about $53 on Instagram and Facebook versus about $17 on Google Ads and $2.45 on email. Platform attribution is imperfect, so treat this as a case for a test.

**Budget:** net result is **$43k against a $269k budget**. Ticketing is $152k (10.7%) under and sponsorship $100k (9.1%) under; marketing underspent by $55k, technology overspent by 6.6%.

## **[REAL]** findings (Active NZ 2023, Sport NZ; national)
- **[REAL-1] Basketball is a top-two team ball sport.** 11.9% of young people aged 5 to 17 played in the last 7 days (2nd of ten team ball sports, behind football). Adults: 4.8% over 12 months (2nd of ten) and 1.3% over 7 days (tied with netball for 2nd).
- **[REAL-2] Scale.** Applying those rates to Stats NZ population gives roughly **103,000 young people** (96,000 to 111,000) and **193,000 adults** (180,000 to 207,000) in 2023. *Assumption: the 15 to 19 age band is split 60/40 between young and adult groups. The range is sampling error only.*
- **[REAL-3] Who plays.** Basketball players are mostly male (75% of young players, 81% of adult players) and young players cluster at ages 12 to 14 (42%). *This is the make-up of players, not a participation rate by group.*

## Recommendations
1. **Fix duplicates and missing dates of birth at the source.** Offer targeted support to the 10 associations with the highest issue rates, and add required fields in the registration form. *Effort: low. Benefit: trusted headline numbers and a larger contactable audience (only 61% of registrations are contactable today).*
2. **Test a shorter mobile registration flow** for two months, and measure completion rate by device. *Effort: medium. Success measure: mobile completion up from 52% towards 60%.*
3. **Run a controlled budget test:** move 20% of Instagram/Facebook budget to search and email for one campaign window, and compare cost per registration. *Effort: low. Success measure: cost per registration down without loss of volume.*

## What we are not sure about
- Campaign conversions are reported by each platform and have not been checked against the registration platform.
- Retention is measured on the 90% of people we can follow, and cannot yet be measured for 2025.
- Synthetic data cannot tell us what is true for any real organisation. The method is the point.
- The real-data figures are survey estimates (adult basketball players in 2023: 142 respondents), with no survey in 2020, and reuse terms for the Sport NZ aggregates are still to be confirmed.

*Sources and definitions: `docs/kpi_definitions.md`, `docs/source_register.csv`. Numbers reproduce with `python run_all.py` (queries q23 to q26 for the real-data figures).*
