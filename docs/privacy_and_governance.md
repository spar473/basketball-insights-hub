# Privacy and governance (prototype)

This is a short design note, not legal advice and not a claim about Basketball New Zealand's actual policies. It shows how I would handle participant data in a reporting pipeline.

## What this prototype does
- **All data is fictional.** Names and emails exist only in the raw synthetic export (`example.org` addresses, invented names).
- **Privacy by design.** The analytic database and every Power BI/Excel input contain **no names, emails or dates of birth**. They hold a salted-hash `person_key`, an age band and categorical fields.
- **Minimum necessary.** Retention needs a stable key; reporting does not need identity.
- **Consent respected.** `marketing_consent` is carried through. Blank means *no consent* until confirmed, and `contactable` requires consent = Y.
- **Small-number suppression.** Association × programme × season counts under 10 are flagged `suppress = 1` and must be hidden in shared reports.
- **Quarantine, don't delete.** Problem records stay in `dq_issue` with a reason, so the association can fix them and the audit trail survives.
- **Provenance.** `data_origin` on every fact table; `docs/source_register.csv` lists each source, its origin and its status.

## What a real deployment would add
| Area | Control |
|---|---|
| Access | Role-based access: identifiable records limited to the platform owner; association users see only their own association; leadership sees aggregates |
| Keys | Hash salt stored in a secrets manager, never in the repo (the demo salt in `src/quality.py` is for illustration only) |
| Retention | Documented retention period; deletion on request; no copies of raw exports in email or shared drives |
| Lawful use | Check collection purposes against the Privacy Act 2020 information privacy principles, and ask the organisation's privacy officer about consent wording and any use of children's data |
| Children | Many participants are minors: apply stricter suppression, and use the parent or guardian's consent for marketing |
| Accessibility | Dashboards with sufficient contrast, colour-blind-safe palette, alt text, and not relying on colour alone |
| Change control | KPI definitions change only through `docs/kpi_definitions.md`, with a date and an owner |
| Incident handling | If a raw export is shared in error, notify the platform owner at once and follow the organisation's breach process |

## Known limitations
- The person key uses name + date of birth. Twins, name changes and data-entry typos break it. The duplicate rule can also join two different people who share a name and birthday (seen in a handful of synthetic cases).
- Shared family email addresses would trigger false positives in the email-based duplicate check in real data. A human review step is recommended before excluding fuzzy matches (DQ03).
