# LakeCover: A governed insurance lakehouse

**Do broker files and claims agree with the policy version that was live at the time, and what is the real loss ratio?**

LakeCover is a fictional UK motor and home insurer. It sells directly, through brokers and through price comparison sites, pays claims through its own team and outside suppliers, and shares risk with reinsurers.

Every table has an executable data contract holding its schema, owner, personal data flags, quality rules and service levels. The same file tells an AI agent what the data means and tells the pipeline how to run it. A row that breaks a rule is quarantined with the rule it broke.

LakeCover is fictional and all data is synthetic. Life, health and commercial insurance are out of scope. No real insurer, broker, customer, vehicle or licence number appears here.

|  |  |
| --- | --- |
| Domains | 7: Customer, Policy, Claims, Distribution, Fraud, Finance, Reference |
| Systems | 30, each with a `_system.yaml` registry |
| Contracts | 160: 58 Bronze, 60 Silver, 42 Gold |
| Data products | 25, each owned by one domain |
| Sources | CSV, JSON weather events, JSON event streams (quotes and in-car devices), XML repair estimates, an Excel broker file, and PDF, image and Word documents |
| Platform | None needed: the contracts are the blueprint. An optional example runs it on Microsoft Fabric |
| Optional delivery | [`platform/fabric`](platform/fabric): Fabric data pipelines, one per system, and shared notebooks |
| Runtime | [LakeLogic Core](https://github.com/LakeLogic/LakeLogic) 2.12.0 or later, spec in [Open Lakehouse Contract](https://github.com/LakeLogic/open-lakehouse-contract) |

## The business it describes

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/lakecover_ontology_dark.svg">
  <img alt="LakeCover business ontology: 12 concepts; Policy, Claim, Quote, Policyholder and Product have the most links" src="docs/images/lakecover_ontology_light.svg" width="760">
</picture>

*The core business concepts, how they relate and the domain that owns each one. Circle size shows how many Silver contracts hold each one. The [business case](docs/business-case.md) defines each one.*

## Source systems

| Domain | System | What it sends |
| --- | --- | --- |
| Customer | Customer records and complaints | address, complaint, consent, policyholder |
| Customer | Contact centre and customer support needs | customer contact, support need |
| Policy | National insured vehicle database | vehicle submission |
| Policy | Policy administration | cover, insured property, insured vehicle, policy, policy version, premium transaction, product, renewal |
| Policy | Policy documents | schedule |
| Policy | Quote and rating engine | quote |
| Policy | Renewal pricing | renewal price |
| Claims | Claim decisions | claim decision |
| Claims | Claims management | claim, claim party, claim payment, claim reserve, recovery |
| Claims | First notification of loss | claim form, damage photo |
| Claims | Garage repair estimates | repair estimate |
| Claims | Claims suppliers and hire vehicles | hire vehicle, supplier, supplier invoice, supplier job |
| Claims | Telematics | driving event, trip |
| Distribution | Broker bordereaux | bordereau control, bordereau harbourside, bordereau northgate |
| Distribution | Broker portal | broker, commission, submission |
| Distribution | Price comparison sites | comparison click |
| Distribution | Delegated authority and broker reviews | binding agreement, broker review |
| Fraud | Shared fraud register | register entry |
| Fraud | Fraud scoring and referrals | fraud score |
| Fraud | Fraud investigations | investigation report |
| Finance | General ledger | gl account, journal entry |
| Finance | Premium finance and direct debits | instalment, instalment plan, payment contact |
| Finance | Regulatory returns | Nothing: it is built from the other systems |
| Finance | Reinsurance treaties | ceded premium, reinsurance recovery, treaty |
| Finance | Reinsurance control and flood scheme | flood cession |
| Finance | Actuarial reserving | reserve projection |
| Reference | Shared calendar | Nothing: it is built from the other systems |
| Reference | Postcode risk | postcode risk |
| Reference | Vehicle models and insurance groups | vehicle model |
| Reference | Weather events | weather event |

## Data products

| Product | Domain | What it answers | Tables |
| --- | --- | --- | --- |
| Policyholder Register | Customer | Every policyholder, with history when they move house. | `gold_dim_policyholder` |
| Complaint Handling | Customer | How long each complaint took, and whether it was resolved within 8 weeks. | `gold_fact_complaint` |
| Policy Register | Policy | Every version of every policy, with the dates each one applied. | `gold_dim_policy`, `gold_dim_product` |
| Vehicle Cover Check | Policy | Vehicles covered by two policies on the same dates. | `gold_dim_vehicle_cover` |
| Premium | Policy | Premium written on each movement, and premium earned each day a policy was in force. | `gold_fact_premium`, `gold_fact_exposure_daily` |
| Quotes and Renewals | Policy | Which quotes became policies, and who renewed at what price. | `gold_fact_quote`, `gold_fact_renewal` |
| Claims Register | Claims | Every claim against the policy version live on its loss date, with payments and reserves. | `gold_fact_claim`, `gold_fact_claim_payment`, `gold_fact_claim_reserve_monthly` |
| Loss Ratio | Claims | Claims incurred over premium earned, by month, product and broker, today and as known at each earlier month end. | `gold_fact_loss_ratio_monthly`, `gold_fact_loss_ratio_as_at` |
| Storm Impact | Claims | What each named storm or flood cost in each postcode district. | `gold_fact_storm_impact` |
| Driver Risk | Claims | Miles, speed and harsh events for each telematics policy, beside its claims. | `gold_fact_driver_risk` |
| Broker Statements | Distribution | Whether each broker's monthly file agrees with its control slip and with the policies it lists. | `gold_fact_bordereau_line`, `gold_fact_bordereau_reconciliation` |
| Broker Commission | Distribution | What each broker earns on each premium movement. | `gold_dim_broker`, `gold_fact_commission` |
| Underwriting Result | Finance | Earned premium less claims, commission and expenses, each month. | `gold_fact_underwriting_result_monthly` |
| Ledger Checks | Finance | Journals that balance, and days when ledger premium differs from the policy system. | `gold_fact_journal`, `gold_fact_premium_reconciliation_daily` |
| Regulator Return | Finance | The monthly return of premium, reinsurance, claims and expenses. | `gold_regulator_solvency_return` |
| Insurance Reference | Reference | Dates, postcode risk and vehicle insurance groups that every domain uses. | `gold_dim_date`, `gold_dim_geography`, `gold_dim_vehicle` |
| Customer Support | Customer | Whether customers who asked for support got it, and the counts behind the half-yearly complaints return. | `gold_support_need_check`, `gold_complaints_return` |
| Renewal Price Fairness | Policy | Each renewal price against what the same customer would pay as new business. | `gold_fact_renewal_price_check` |
| Vehicle Database Check | Policy | Insured vehicles the national database does not show, shows late, or still shows after cover ended. | `gold_vehicle_database_check` |
| Claim Outcomes | Claims | How many claims are accepted for each product and peril, how long decisions take, and refusals our own records do not support. | `gold_fact_claim_decision`, `gold_claim_outcomes_by_peril` |
| Supplier Performance | Claims | Days each supplier takes against its target, invoices against what was authorised, and hire that ran on after the repair. | `gold_fact_supplier_job`, `gold_fact_hire_vehicle` |
| Broker Oversight | Distribution | Policies a broker had no authority to agree, premium against each limit, and reviews that are overdue. | `gold_fact_authority_check`, `gold_broker_oversight` |
| Monthly Payments | Finance | What was collected and missed on each payment plan, and whether help came before cover was stopped. | `gold_fact_instalment_plan` |
| Reserving | Finance | The claims triangle, and whether the actuaries' extract agrees with the claims system. | `gold_claims_triangle`, `gold_reserving_data_check` |
| Reinsurance Control | Finance | Money reinsurers owe that was never claimed, and homes passed to the flood scheme that do not qualify. | `gold_reinsurance_recovery_check`, `gold_flood_cession_check` |

## What you can learn

| Your focus | What to inspect |
| --- | --- |
| Underwriting | [`gold_fact_loss_ratio_monthly`](contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml): claims incurred and premium earned, by month, product and broker |
| Claims | [`gold_fact_claim`](contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml): every claim checked against the policy version live on its loss date |
| Brokers | [`gold_fact_bordereau_reconciliation`](contracts/distribution/bordereaux/contracts/gold/gold_fact_bordereau_reconciliation.yaml): two file layouts, one meaning, checked against each broker's control slip |
| Fraud | [`silver_fraud_scoring_fraud_referral`](contracts/fraud/fraud_scoring/contracts/silver/silver_fraud_scoring_fraud_referral.yaml): the scores that sent a claim to the counter-fraud team, and why |
| Finance | [`gold_fact_premium_reconciliation_daily`](contracts/finance/general_ledger/contracts/gold/gold_fact_premium_reconciliation_daily.yaml): days when ledger premium and the policy system differ |
| Pricing | [`gold_fact_driver_risk`](contracts/claims/telematics/contracts/gold/gold_fact_driver_risk.yaml): how each telematics policy is driven, beside what it has claimed |
| Claim outcomes | [`gold_claim_outcomes_by_peril`](contracts/claims/claim_decisions/contracts/gold/gold_claim_outcomes_by_peril.yaml): acceptance by product and peril, so a low rate for storm is not hidden in an average |
| Suppliers | [`gold_fact_supplier_job`](contracts/claims/supplier_network/contracts/gold/gold_fact_supplier_job.yaml): days against target, invoices against authority, jobs nobody has started |
| Fair pricing | [`gold_fact_renewal_price_check`](contracts/policy/renewal_pricing/contracts/gold/gold_fact_renewal_price_check.yaml): each renewal price against the new business price |
| Roadside checks | [`gold_vehicle_database_check`](contracts/policy/insured_vehicle_database/contracts/gold/gold_vehicle_database_check.yaml): insured vehicles a police check would not find |
| Delegated authority | [`gold_broker_oversight`](contracts/distribution/delegated_authority/contracts/gold/gold_broker_oversight.yaml): limits, overdue reviews, open findings and files that do not agree, one row per broker |
| Customers who need support | [`gold_support_need_check`](contracts/customer/customer_care/contracts/gold/gold_support_need_check.yaml): whether the adjustment a customer asked for was used |
| Missed payments | [`gold_fact_instalment_plan`](contracts/finance/instalments/contracts/gold/gold_fact_instalment_plan.yaml): whether help was offered before cover was stopped |
| Reserving | [`gold_reserving_data_check`](contracts/finance/reserving/contracts/gold/gold_reserving_data_check.yaml): the actuaries' extract against the claims system, by month of loss |
| Reinsurance | [`gold_reinsurance_recovery_check`](contracts/finance/reinsurance_desk/contracts/gold/gold_reinsurance_recovery_check.yaml): the reinsurer's share of each claim, and what never came back |

## How AI agents work from it

Agents and engineers read and change the same files.

| What an agent needs | Where it is declared |
| --- | --- |
| What a field means | `description` on the field, in the contract |
| Who owns it | `ownership` in `_domain.yaml` |
| What is sensitive | `pii: true` on the field |
| How fresh and complete it should be | `slo` in `_domain.yaml` |
| What it depends on | `depends_on` in the system registry, `links` in the contract |
| Business concepts and how they relate | `concepts` and `relationships` in `_domain.yaml` |
| Agreed metrics | `metrics` in the contract |
| What went wrong | Quarantine rows and the run log |

A relationship, with the join columns written down:

```yaml
# contracts/customer/_domain.yaml
relationships:
- from: Policyholder
  verb: lives at
  to: Address
  cardinality: one_to_many
  x-columns:
    Policyholder: policyholder_id
    Address: policyholder_id
```

An agreed metric, defined once:

```yaml
# contracts/claims/claim_decisions/contracts/gold/gold_claim_outcomes_by_peril.yaml
metrics:
- name: Claims acceptance rate
  expression: SUM(accepted) * 1.0 / NULLIF(SUM(decided), 0)
  additivity: non_additive
  format: 0.0%
  description: Claims accepted in full or in part over claims decided.
```

## Planted problems

The data generator plants these on purpose, so you can see each check catch something.

| Problem | Where it is caught |
| --- | --- |
| A claim dated before its policy started | Quarantined in `gold_fact_claim` |
| A loss on a day no version of the policy covers | Quarantined in `gold_fact_claim` |
| A windscreen payment larger than the sum insured | Quarantined in `gold_fact_claim_payment` |
| Two policies covering the same vehicle on the same dates | Kept and flagged in `gold_dim_vehicle_cover` |
| A broker file with a renamed column | Every line of that file quarantined in Silver |
| A quoted driver aged 15 | Quarantined in Silver |
| A trip at 400 mph | Quarantined in Silver |
| A vehicle registration typed into a claim note | Quarantined in Silver |
| A broker file whose total does not match its lines | `gold_fact_bordereau_reconciliation`: `total_mismatch` |
| A storm claim turned down for no storm, on a day the weather service recorded one there | Kept, with the result `storm_was_recorded`, in `gold_fact_claim_decision` |
| A complaint still open after 8 weeks | Kept and flagged in `gold_fact_complaint` |
| A renewal priced above what a new customer would pay | Kept, with the result `above_new_business_price`, in `gold_fact_renewal_price_check` |
| An insured vehicle missing from the national database | Kept, with the result `missing`, in `gold_vehicle_database_check` |
| A vehicle that reached the database 11 days after cover began | Kept, with the result `late`, in `gold_vehicle_database_check` |
| A vehicle still shown as insured after its cover ended | Kept, with the result `still_shown`, in `gold_vehicle_database_check` |
| Cover stopped three days after a missed payment, with no help offered | Kept, with the result `stopped_without_help`, in `gold_fact_instalment_plan` |
| Two missed payments and no contact with the customer | Kept, with the result `missed_no_contact`, in `gold_fact_instalment_plan` |
| A claim turned down with no reason written down | Quarantined in `silver_claim_decisions_claim_decision` |
| A reserve sent as text (TBC) | Landed as text in Bronze, quarantined in `silver_claims_system_claim_reserve` |
| A drying or repair job nobody has started | Kept, with the result `not_started`, in `gold_fact_supplier_job` |
| One job invoiced twice | Kept, with the result `invoiced_twice`, in `gold_fact_supplier_job` |
| A hire car paid for long after the repair was finished | Kept, with the result `ran_on`, in `gold_fact_hire_vehicle` |
| A customer who asked for calls only, sent an email | Kept, with the result `not_followed`, in `gold_support_need_check` |
| A home worth more than the broker may agree | Kept, with the result `risk_too_large`, in `gold_fact_authority_check` |
| A reinsurer's share of a claim never asked for | Kept, with the result `not_recovered`, in `gold_reinsurance_recovery_check` |
| A broker review 26 days overdue | Kept, with the result `review_overdue`, in `gold_broker_oversight` |
| An actuarial extract that left out a payment | Kept, with the result `incomplete`, in `gold_reserving_data_check` |
| A home built after 2008 passed to the flood scheme | Kept, with the result `ceded_not_eligible`, in `gold_flood_cession_check` |
| An older home at high flood risk not passed to the scheme | Kept, with the result `eligible_not_ceded`, in `gold_flood_cession_check` |

It also plants cases that look wrong and must pass: a loss while cover was live but reported after the policy was cancelled, a renewal at exactly
the new business price, a vehicle record rejected and corrected the same evening, cover stopped after help and proper notice, a storm claim
turned down on a day with no storm there, and a home worth exactly the most a broker may agree.

## Sample report

[`platform/reports/`](platform/reports/) holds a Power BI semantic model and a four-page report on the Gold tables.

| Page | What it answers |
| --- | --- |
| Underwriting | Loss ratio and combined ratio, with premium and claims by month |
| Products & Brokers | Which product or broker the losses come from |
| Claims & Exceptions | Claim cost, time to settle, fraud referrals and vehicles insured twice |
| Reconciliation | Broker files against their control slips, and the ledger against the policy system |

To change the report, edit `make_report.py` and run it again. Publish with `deploy_to_fabric.py`.

## Run it

The contracts need no platform: LakeLogic reads, checks and explains them as they are. To build the tables yourself, use the optional Microsoft Fabric example below. [Limits](#limits) says what has been run and where.

### On Microsoft Fabric

You need a Fabric capacity, a workspace you administer, `az login` as that workspace's admin, and `pip install pyyaml requests`.

```bash
cd platform/fabric
python deploy.py --workspace <workspace> --lakehouse <lakehouse> [--capacity <guid>]
```

Then run **`pl_data_00_mesh_orchestrator`** in the workspace. The first time, set `generate_estate_first` to true, which fills each system's landing folder with sample rows made from its Bronze contract. It is off by default, and without files there is nothing to load. The pipeline then runs every system in dependency order.

To deploy from GitHub instead, see [Deploy from GitHub](docs/deploy-from-github.md).

Running it uses paid compute. No live source credentials are needed.

### Realistic data

The orchestrator's seed makes plain sample rows. The insurance generator adds the planted problems and the expected figures:

```bash
cd scripts/cover_data
python -m generators.generate --scale demo --out ../../data
python -m pytest tests -q
```

Scales are `demo` (a few hundred policyholders), `integration` (2,000) and `benchmark` (20,000). The same seed makes the same files.
`data/manifest.json` lists each planted problem and the figures to expect. Copy each `data/landing/<domain>/<system>/` folder
into that domain's landing folder, then run the orchestrator with seeding off.

### Check it without a platform

```bash
python platform/scripts/validate_release.py
```

## Verify a run

A finished job is not proof. Check accepted and rejected rows in each domain's `quarantine` tables, run status and quality results in the `lakelogic` tables, and freshness and row counts from the service level job.

## Limits

- In December 2026 every contract ran on a laptop against the generated data, and every planted problem was caught. It has not been run on Microsoft Fabric.
- The sample has more and smaller claims per policy than a real book, so every check has something to find. The loss ratio is in a believable range but it is not a benchmark.
- Targets such as 14 days to start a job, and limits such as a broker's largest risk, are demonstration settings.
- The complaints and solvency returns are illustrative counts and totals. They are not the regulator's own templates.
- There is no test yet for a storm claim's wind speed, or for whether a cash settlement was right for the customer.
- A claim that fails the cover check is held back, so it is not in the loss ratio. Read the quarantine table beside the ratio.
- A registration in a claim note is quarantined, not masked in place.
- Late, resent and restarted files are in the design but not yet in the generator.
- Synthetic tests do not prove production performance, security or financial correctness.
- Separate lakehouses and declared owners do not create team permissions. Set those yourself.
- The retention and erasure jobs do not make you compliant with any law.
- Do not run reset pipelines against production tables.

## Documentation

| Read | For |
| --- | --- |
| [Business case](docs/business-case.md) | The problem, who owns what, the concepts and a story you can present |
| [Architecture reference](docs/architecture-reference.md) | Layout, run order, naming and adding a source system |
| [Data product walkthrough](docs/data-product-walkthrough.md) | One product from source to SQL |
| [Blueprint design](docs/blueprint.md) | The design this repository was built from |

This repository is [Apache 2.0 licensed](LICENSE); retain the required notices when reusing it.
