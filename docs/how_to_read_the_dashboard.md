# How to read the dashboard (one-page guide)

*For association administrators and leadership. All numbers in this prototype are synthetic.*

## 1. Executive summary
Five numbers and three decisions. If you read one page, read this.
- **Unique registrations** — people-seasons after duplicates are removed. Compare with **Raw rows** to see how much an unchecked export overstates participation.
- **Net result vs budget** — green is favourable, red is unfavourable. For income, above budget is good; for spending, below budget is good.
- **Contactable %** — registrations we can legitimately email: consent recorded as Yes and a valid address.

## 2. Participation and data quality
- **Growth by region** — blue is faster growth, orange slower. Use the season slicer first.
- **Retention** — of the people we can follow, the share who registered again next season. People with no usable date of birth cannot be followed, so the "trackable" figure is shown beside it.
- **Association league table** — percentage of an association's records with a serious issue. Use it to offer support, not to rank anyone publicly. Counts under 10 are hidden.

## 3. Marketing, web and fans
- **Cost per registration** — spend divided by registrations the platform attributes to the campaign. Compare channels, but remember each platform counts its own conversions.
- **Registration funnel** — sessions → started → completed. Compare desktop and mobile completion; a large gap means the form is hard to use on that device.
- **NPS** — likelihood to recommend, from −100 to +100. Small groups, so treat gaps under about 10 points with caution.

## 4. Finance
- **Variance** = actual − budget. **Direction** is already worked out for you.
- **Ledger check** — ticketing in the finance ledger must equal the ticket-sales detail. Anything other than 0.00 needs investigating before reporting.

## Fixing the most common data problems
| Issue (rule) | What it means | How to fix it in your registration records |
|---|---|---|
| Duplicate (DQ01-DQ03) | Same person registered twice | Merge the records; keep the one with the most complete details. If it's two people (twins, same name and birthday), mark them as distinct |
| Date of birth missing or impossible (DQ04, DQ05) | Can't age-band or follow the person | Ask the participant or parent to confirm. Don't guess |
| Age outside programme range (DQ07) | Wrong DOB or wrong programme | Check the DOB first, then the programme |
| Consent blank (DQ11) | We must treat this as "no" | Ask at the next touch point; record Yes or No |
| Email invalid (DQ10) | We can't reach them | Correct the address; never create a placeholder |
| Region conflicts with association (DQ09) | Different region typed | Use the association's own region |
| Region, gender, date format (DQ08, DQ13, DQ06) | Formatting only | Fixed automatically in reporting; use the drop-down going forward |

**Rule of thumb:** fix at the source (the registration platform), not in the report. Reports should be repeatable from the source system.
