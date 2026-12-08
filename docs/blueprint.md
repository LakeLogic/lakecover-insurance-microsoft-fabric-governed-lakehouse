# LakeCover: insurance blueprint (draft)

The design this repository was built from (spec of 2026-12-03, kept as written apart from this
line). What was built, and where it differs, is in the README.

LakeCover is a fictional UK motor and home insurer, selling directly and through brokers. All
data is synthetic. Life, health and commercial insurance are out of scope.

## Business question

Do broker files and claims agree with the policy version that was live at the time, and what is the real loss ratio?

If it goes unanswered: Prices and broker terms set on a loss ratio that is wrong.

## Minimum working slice

Policy administration with versions, one broker bordereau layout and claims: the cover-date check, loss ratio and five planted problems with expected counts.

## 1. Domains and source systems

| Domain | Source system | What it holds | Shape | Arrives |
|---|---|---|---|---|
| Customer | CRM | Policyholders, addresses, consents | Structured | Batch, daily changes |
| Policy | Quote engine | Quotes and the rating factors behind each price | Semi-structured (JSON events) | Stream |
| | Policy administration | Policies, covers, endorsements (mid-term changes), renewals | Structured | Batch, incremental |
| | Policy documents | Schedules and certificates | Documents (PDF) | Batch |
| Claims | Claims system | Claims, reserves, payments, recoveries | Structured | Batch, incremental with corrections |
| | First notice of loss | Claim forms, damage photos, repair estimates | Documents (PDF, images) | Batch, as files land |
| | Telematics | Driving events from in-car devices (speed, braking, trips) | Semi-structured (JSON) | Stream |
| | Repair network | Garage estimates and invoices | Semi-structured (XML) over an API | Batch, paged |
| Distribution | Broker portal | Brokers, submissions, commissions | Structured | Batch |
| | Broker bordereaux | Monthly premium and claim lists from each broker, each in its own layout | Excel and CSV | Batch, monthly, late |
| | Price comparison sites | Quote requests and click-throughs | CSV over SFTP | Batch, daily |
| Fraud | Fraud scoring | Claim fraud scores and referrals | Semi-structured (JSON) | Stream |
| | Shared fraud register | Industry list of known claimants and vehicles | CSV | Batch, full replace |
| | Investigations | Investigator reports | Documents (Word) | Batch |
| Finance | General ledger | Premium, claims and commission postings | Structured | Batch |
| | Reinsurance | Treaties, premiums ceded, recoveries | Structured, plus treaty PDFs | Batch, quarterly |
| | Regulator return (outbound) | Solvency figures sent out | CSV out over SFTP | Batch, outbound |
| Reference | Vehicle register | Make, model, insurance group | CSV | Batch, full reload |
| | Postcode risk | Flood and theft risk by postcode | CSV | Batch, full reload |
| | Weather | Storm and flood events | Semi-structured (JSON from an API) | Batch, daily |

## 2. What each source tests

| Pattern | Where it shows up |
|---|---|
| Full reload | Vehicle register, postcode risk, fraud register |
| Incremental by date | Policies, claims |
| Change history | A policy's cover changes mid-term; the price depends on which version was live |
| Snapshots | Claim reserves at each month end |
| Late files | Broker bordereaux arriving a month late |
| Many layouts, one meaning | Each broker's Excel file has different column names |
| Reopened records | A closed claim is reopened |
| Nested data | A quote holds a list of drivers, each with convictions |
| Document extraction | Claim form fields, repair estimate lines, investigator reports |
| High-volume stream | Telematics events |
| Status changes (kept, never deleted) | A policy is cancelled; a claim is closed and later reopened |
| Source deletions | A quote missing from the next full extract |
| Privacy actions | A quote-only customer is erased in full; a past policyholder's personal fields are erased under policy |

## 3. Silver tables

- Customer: `policyholder`, `address`, `consent`
- Policy: `quote`, `quote_driver`, `policy`, `policy_version`, `cover`, `insured_vehicle`, `insured_property`, `renewal`
- Claims: `claim`, `claim_party`, `claim_reserve`, `claim_payment`, `recovery`, `repair_estimate`, `claim_document`, `trip`, `driving_event`
- Distribution: `broker`, `submission`, `commission`, `bordereau_line`, `comparison_click`
- Fraud: `fraud_score`, `fraud_referral`, `register_entry`, `investigation`
- Finance: `journal_entry`, `reinsurance_treaty`, `ceded_premium`, `reinsurance_recovery`
- Reference: `vehicle_model`, `postcode_risk`, `weather_event`

## 4. Gold

Dimensions: policyholder (with history), policy (with history), product, broker, vehicle,
property, peril, date, geography.

| Fact | One row is | Example use |
|---|---|---|
| `fact_quote` | One quote | Quote-to-sale rate |
| `fact_premium` | One premium movement on a policy | Written and earned premium |
| `fact_claim` | One claim | Frequency, settlement time |
| `fact_claim_payment` | One payment | Paid claims |
| `fact_claim_reserve_monthly` | One claim per month end | Reserve movement |
| `fact_exposure_daily` | One policy per day in force | Earned exposure for rates |
| `fact_commission` | One commission line | Broker cost |

Cross-domain products: Loss ratio by product and broker; Renewal book; Storm impact (claims
joined to weather events); Driver risk (telematics joined to claims).

Agreed metrics: gross written premium, earned premium, loss ratio, combined ratio, claims
frequency, average claim cost, average settlement time, quote-to-sale rate, renewal retention,
fraud referral rate, complaints resolved within 8 weeks.

## 5. Governance

Retention periods and privacy rules below are the fictional company's demonstration policy, set per customer in a real deployment, not legal guidance. A classification tag only says what the data is; masking, restricted access and erasure are separate steps, each with evidence that it ran.

- Personal data: name, date of birth, address, driving licence number, vehicle registration,
  bank details, driving convictions, injury details (special category), photos, trip locations.
- Retention: policies and claims 7 years after closure; injury claims longer; telematics trips
  13 months; unconverted quotes 12 months.
- Erasure: a customer who only ever had a quote is erased in full; a past policyholder keeps the
  policy and claim records the policy requires.
- Reconciliation: premium in the policy system matches the ledger; each claim's paid-to-date never
  exceeds its incurred amount (paid plus open reserve) on the same date; broker bordereaux totals match the policies they list.

## 6. Planted problems

- A claim dated before its policy started.
- A claim whose loss date falls outside every version of the policy's cover. (A claim reported after cancellation for a loss while cover was live must pass; the generator plants both.)
- A payment larger than the sum insured.
- Two policies covering the same vehicle on the same dates: flagged for review, not rejected.
- A broker bordereau with a renamed column.
- A driver aged 15.
- A telematics trip at 400 mph.
- A registration number in a free-text note that should be masked.
- A bordereau total that does not match its lines.

## 7. Size

Three scales, one generator, one seed:
- **Demo:** about 1% of benchmark. Runs in minutes on a laptop; every planted problem can be counted by hand.
- **Integration:** about 10%. Several files per source, a restart mid-run, late and resent files.
- **Benchmark:** the volumes below, with compute and timings recorded alongside the results.

About 28 source tables, 32 Silver, 16 Gold, 7 domains. Benchmark: 20,000 policyholders, 25,000
policies, 3,000 claims, 2M telematics events.

## Open questions

1. Motor and home only, or add pet or travel for variety?
2. Keep telematics? It is the largest stream and the strongest story.
