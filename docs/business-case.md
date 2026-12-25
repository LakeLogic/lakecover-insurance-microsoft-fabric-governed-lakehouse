# LakeCover: the business case

[Back to the README](../README.md)

LakeCover is a fictional UK motor and home insurer. It sells directly, through brokers and through price comparison sites, pays claims through its own team and outside suppliers, and shares risk with reinsurers. Every number is synthetic.

## The problem

An insurer pays claims on terms that change during the year, and much of its business arrives in other people's files.

- **Claims** checks a loss against the policy as it looks today. The terms on the day of the loss may have been different.
- **Distribution** receives each broker's monthly file in its own layout. One renamed column can drop a whole month.
- **Finance** books premium from the policy system. Some days the two do not agree, and nobody can say which policy caused it.
- **Claims suppliers** hold the customer's experience. A job nobody has started, or a hire car that runs on, is seen only when someone complains.
- **Conduct** must show that customers are treated fairly: renewal prices, refusals, missed payments and support needs. Each sits in a different system.
- **Reinsurance and reserving** work from extracts. Money owed is never claimed, or an estimate rests on a file with a payment missing.
- **Underwriting** quotes a loss ratio. Two teams can reach two figures by choosing different dates.
- **AI agents inherit all of this.** Ask one for the loss ratio and it can only answer from what is written down.

## Who owns what

| Domain | Accountable owner | Systems |
| --- | --- | --- |
| Customer | Head of Customer Operations | crm, customer care |
| Policy | Head of Underwriting | insured vehicle database, policy admin, policy documents, quote engine, renewal pricing |
| Claims | Claims Director | claim decisions, claims system, fnol, repair network, supplier network, telematics |
| Distribution | Head of Broker Distribution | bordereaux, broker portal, comparison sites, delegated authority |
| Fraud | Head of Counter Fraud | fraud register, fraud scoring, investigations |
| Finance | Chief Financial Officer | general ledger, instalments, regulator return, reinsurance, reinsurance desk, reserving |
| Reference | Head of Pricing | internal, postcode risk, vehicle register, weather |

Ownership is declared in each domain's `_domain.yaml`.

## Business ontology

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/lakecover_ontology_dark.svg">
  <img alt="LakeCover business ontology: 12 concepts; Policy, Claim, Quote, Policyholder and Product have the most links" src="images/lakecover_ontology_light.svg" width="760">
</picture>

*Circle size is how many Silver contracts carry the concept's identifier. A shared column name is a hint, not proof of a valid join; the relationships below say how each one joins.*

### Concepts

| Concept | Meaning | Identifier | Owner | Contract |
| --- | --- | --- | --- | --- |
| Policyholder | A person who holds a policy, or who has only asked for a quote. | `policyholder_id` | Customer | [`silver_crm_policyholder`](../contracts/customer/crm/contracts/silver/silver_crm_policyholder.yaml) |
| Address | Somewhere a policyholder lived, with the dates it applied. | `address_id` | Customer | [`silver_crm_address`](../contracts/customer/crm/contracts/silver/silver_crm_address.yaml) |
| Consent | What a policyholder agreed to, such as marketing or device tracking. | `consent_id` | Customer | [`silver_crm_consent`](../contracts/customer/crm/contracts/silver/silver_crm_consent.yaml) |
| Complaint | A complaint about a policy, and how it was resolved. | `complaint_id` | Customer | [`silver_crm_complaint`](../contracts/customer/crm/contracts/silver/silver_crm_complaint.yaml) |
| Support need | What a customer told the insurer they need, such as phone calls only. Broad on purpose, with no diagnosis. | `need_id` | Customer | [`silver_customer_care_support_need`](../contracts/customer/customer_care/contracts/silver/silver_customer_care_support_need.yaml) |
| Customer contact | One call, email, letter or chat with a customer. | `contact_id` | Customer | [`silver_customer_care_customer_contact`](../contracts/customer/customer_care/contracts/silver/silver_customer_care_customer_contact.yaml) |
| Product | A type of cover sold, for motor or home. | `product_code` | Policy | [`silver_policy_admin_product`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_product.yaml) |
| Quote | A price offered to someone. | `quote_id` | Policy | [`silver_quote_engine_quote`](../contracts/policy/quote_engine/contracts/silver/silver_quote_engine_quote.yaml) |
| Quoted driver | A driver named on a quote, with their age that day. | `driver_no` | Policy | [`silver_quote_engine_quote_driver`](../contracts/policy/quote_engine/contracts/silver/silver_quote_engine_quote_driver.yaml) |
| Policy | An agreement to insure, from its first day to its last. | `policy_id` | Policy | [`silver_policy_admin_policy`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_policy.yaml) |
| Policy version | The terms of a policy between two dates. A change during the year starts a new one. | `version_no` | Policy | [`silver_policy_admin_policy_version`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_policy_version.yaml) |
| Cover limit | The most a policy version pays for one kind of loss, and the excess. | `cover_id` | Policy | [`silver_policy_admin_cover`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_cover.yaml) |
| Insured vehicle | A vehicle on a policy version, with the dates it was covered. | `vehicle_id` | Policy | [`silver_policy_admin_insured_vehicle`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_insured_vehicle.yaml) |
| Insured home | A home on a policy, with its rebuild value. | `property_id` | Policy | [`silver_policy_admin_insured_property`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_insured_property.yaml) |
| Premium | The yearly price of a policy version, in pounds, including insurance premium tax. | `annual_premium` | Policy | [`silver_policy_admin_policy_version`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_policy_version.yaml) |
| Earned premium | The part of the yearly premium for days already insured, one 365th for each day in force. | `earned_premium` | Policy | [`gold_fact_exposure_daily`](../contracts/policy/policy_admin/contracts/gold/gold_fact_exposure_daily.yaml) |
| Premium movement | Money added to or taken off a policy's price. | `transaction_id` | Policy | [`silver_policy_admin_premium_transaction`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_premium_transaction.yaml) |
| Renewal | An invitation to renew, and the decision. | `renewal_id` | Policy | [`silver_policy_admin_renewal`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_renewal.yaml) |
| Renewal price | The price invited at renewal beside the equivalent new business price. | `renewal_id` | Policy | [`silver_renewal_pricing_renewal_price`](../contracts/policy/renewal_pricing/contracts/silver/silver_renewal_pricing_renewal_price.yaml) |
| Vehicle submission | A record sent to the national database of insured vehicles, and its answer. | `submission_id` | Policy | [`silver_insured_vehicle_database_vehicle_submission`](../contracts/policy/insured_vehicle_database/contracts/silver/silver_insured_vehicle_database_vehicle_submission.yaml) |
| Policy schedule | The document sent to a customer that sets out their cover and premium, at the start and after each change. | No single column | Policy | [`silver_policy_documents_schedule`](../contracts/policy/policy_documents/contracts/silver/silver_policy_documents_schedule.yaml) |
| Claim | A loss reported on a policy. | `claim_id` | Claims | [`silver_claims_system_claim`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_claim.yaml) |
| Claim party | A person involved in a claim, such as a driver or witness. | `party_id` | Claims | [`silver_claims_system_claim_party`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_claim_party.yaml) |
| Claim payment | Money paid out on a claim. | `payment_id` | Claims | [`silver_claims_system_claim_payment`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_claim_payment.yaml) |
| Claim reserve | Money set aside at a month end for what a claim is still expected to cost. | `claim_id` | Claims | [`silver_claims_system_claim_reserve`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_claim_reserve.yaml) |
| Incurred claims | What claims have cost so far, paid plus still reserved, as known on one valuation date. | `incurred_claims` | Claims | [`gold_fact_loss_ratio_as_at`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_as_at.yaml) |
| Recovery | Money that came back on a claim, from another insurer, from salvage or as the excess. | `recovery_id` | Claims | [`silver_claims_system_recovery`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_recovery.yaml) |
| Repair estimate | A garage's price to repair a vehicle. | `EstimateId` | Claims | [`silver_repair_network_repair_estimate`](../contracts/claims/repair_network/contracts/silver/silver_repair_network_repair_estimate.yaml) |
| Trip | One journey recorded by an in-car device. | `trip_id` | Claims | [`silver_telematics_trip`](../contracts/claims/telematics/contracts/silver/silver_telematics_trip.yaml) |
| Driving event | Harsh braking, speeding or phone use during a trip. | `event_id` | Claims | [`silver_telematics_driving_event`](../contracts/claims/telematics/contracts/silver/silver_telematics_driving_event.yaml) |
| Claim decision | Whether a claim was accepted, accepted in part, declined or withdrawn, and why. | `claim_id` | Claims | [`silver_claim_decisions_claim_decision`](../contracts/claims/claim_decisions/contracts/silver/silver_claim_decisions_claim_decision.yaml) |
| Supplier | An approved garage, drying firm, builder or replacement service. | `supplier_id` | Claims | [`silver_supplier_network_supplier`](../contracts/claims/supplier_network/contracts/silver/silver_supplier_network_supplier.yaml) |
| Supplier job | Work given to a supplier on a claim. | `job_id` | Claims | [`silver_supplier_network_supplier_job`](../contracts/claims/supplier_network/contracts/silver/silver_supplier_network_supplier_job.yaml) |
| Supplier invoice | What a supplier charged for a job. | `invoice_id` | Claims | [`silver_supplier_network_supplier_invoice`](../contracts/claims/supplier_network/contracts/silver/silver_supplier_network_supplier_invoice.yaml) |
| Hire vehicle | A courtesy car or credit hire vehicle used while a repair is under way. | `hire_id` | Claims | [`silver_supplier_network_hire_vehicle`](../contracts/claims/supplier_network/contracts/silver/silver_supplier_network_hire_vehicle.yaml) |
| Claim document | A photo of the damage sent in to support a claim, with the date it was taken. | No single column | Claims | [`silver_fnol_claim_document`](../contracts/claims/fnol/contracts/silver/silver_fnol_claim_document.yaml) |
| Claim form | The form that first tells the insurer about a loss, with its date, cause and estimated cost. | No single column | Claims | [`silver_fnol_claim_form`](../contracts/claims/fnol/contracts/silver/silver_fnol_claim_form.yaml) |
| Broker | A firm that sells policies for the insurer. | `broker_id` | Distribution | [`silver_broker_portal_broker`](../contracts/distribution/broker_portal/contracts/silver/silver_broker_portal_broker.yaml) |
| Broker submission | Business a broker sent in, and what became of it. | `submission_id` | Distribution | [`silver_broker_portal_submission`](../contracts/distribution/broker_portal/contracts/silver/silver_broker_portal_submission.yaml) |
| Commission line | What a broker earns on one premium movement. | `commission_id` | Distribution | [`silver_broker_portal_commission`](../contracts/distribution/broker_portal/contracts/silver/silver_broker_portal_commission.yaml) |
| Broker statement | The slip sent with a broker's monthly file: how many lines and how much premium it should hold. | `bdx_period` | Distribution | [`silver_bordereaux_bordereau_control`](../contracts/distribution/bordereaux/contracts/silver/silver_bordereaux_bordereau_control.yaml) |
| Binding agreement | What a broker may agree on the insurer's behalf, with its limits and dates. | `agreement_id` | Distribution | [`silver_delegated_authority_binding_agreement`](../contracts/distribution/delegated_authority/contracts/silver/silver_delegated_authority_binding_agreement.yaml) |
| Broker review | A check the insurer makes of a broker, with the findings still open. | `review_id` | Distribution | [`silver_delegated_authority_broker_review`](../contracts/distribution/delegated_authority/contracts/silver/silver_delegated_authority_broker_review.yaml) |
| Bordereau line | One policy sale or change listed in a broker's monthly file, with its premium and commission. | No single column | Distribution | [`gold_fact_bordereau_line`](../contracts/distribution/bordereaux/contracts/gold/gold_fact_bordereau_line.yaml) |
| Comparison site click | A quote request or visit that came from a price comparison site, and what it cost the insurer. | `click_id` | Distribution | [`silver_comparison_sites_comparison_click`](../contracts/distribution/comparison_sites/contracts/silver/silver_comparison_sites_comparison_click.yaml) |
| Fraud score | How likely a claim is to be fraudulent, scored when reported and at each update. | `score_id` | Fraud | [`silver_fraud_scoring_fraud_score`](../contracts/fraud/fraud_scoring/contracts/silver/silver_fraud_scoring_fraud_score.yaml) |
| Investigation | An investigator's report on a claim. | `file_path` | Fraud | [`silver_investigations_investigation`](../contracts/fraud/investigations/contracts/silver/silver_investigations_investigation.yaml) |
| Fraud referral | A claim passed to the counter-fraud team because its fraud score was too high. | `claim_id` | Fraud | [`silver_fraud_scoring_fraud_referral`](../contracts/fraud/fraud_scoring/contracts/silver/silver_fraud_scoring_fraud_referral.yaml) |
| Ledger account | A line in the chart of accounts. | `gl_account_code` | Finance | [`silver_general_ledger_gl_account`](../contracts/finance/general_ledger/contracts/silver/silver_general_ledger_gl_account.yaml) |
| Journal line | One debit or credit in the ledger. | `journal_id` | Finance | [`silver_general_ledger_journal_entry`](../contracts/finance/general_ledger/contracts/silver/silver_general_ledger_journal_entry.yaml) |
| Reinsurance treaty | An agreement that passes part of the risk to another insurer. | `treaty_id` | Finance | [`silver_reinsurance_treaty`](../contracts/finance/reinsurance/contracts/silver/silver_reinsurance_treaty.yaml) |
| Ceded premium | Premium passed to a reinsurer for one quarter. | `cession_id` | Finance | [`silver_reinsurance_ceded_premium`](../contracts/finance/reinsurance/contracts/silver/silver_reinsurance_ceded_premium.yaml) |
| Reinsurance recovery | Claim money paid back by a reinsurer. | `ri_recovery_id` | Finance | [`silver_reinsurance_reinsurance_recovery`](../contracts/finance/reinsurance/contracts/silver/silver_reinsurance_reinsurance_recovery.yaml) |
| Payment plan | An agreement to pay the yearly premium in instalments, with its charge and rate. | `plan_id` | Finance | [`silver_instalments_instalment_plan`](../contracts/finance/instalments/contracts/silver/silver_instalments_instalment_plan.yaml) |
| Instalment | One direct debit due on a payment plan. | `instalment_id` | Finance | [`silver_instalments_instalment`](../contracts/finance/instalments/contracts/silver/silver_instalments_instalment.yaml) |
| Payment message | A reminder, an offer of help or a cancellation notice about a missed payment. | `contact_id` | Finance | [`silver_instalments_payment_contact`](../contracts/finance/instalments/contracts/silver/silver_instalments_payment_contact.yaml) |
| Flood cession | A home passed to the national flood reinsurance scheme. | `cession_ref` | Finance | [`silver_reinsurance_desk_flood_cession`](../contracts/finance/reinsurance_desk/contracts/silver/silver_reinsurance_desk_flood_cession.yaml) |
| Journal | A set of ledger entries posted together, where debits must equal credits. | `journal_id` | Finance | [`gold_fact_journal`](../contracts/finance/general_ledger/contracts/gold/gold_fact_journal.yaml) |
| Vehicle model | A make and model, with its insurance group. | `vehicle_model_code` | Reference | [`silver_vehicle_register_vehicle_model`](../contracts/reference/vehicle_register/contracts/silver/silver_vehicle_register_vehicle_model.yaml) |
| Postcode district | An area, with its flood and theft risk. | `postcode_district` | Reference | [`silver_postcode_risk_postcode_risk`](../contracts/reference/postcode_risk/contracts/silver/silver_postcode_risk_postcode_risk.yaml) |

### Relationships

| Relationship | Joins on | How many |
| --- | --- | --- |
| Policyholder lives at Address | `policyholder_id` | one to many |
| Policyholder gives Consent | `policyholder_id` | one to many |
| Policyholder makes Complaint | `policyholder_id` | one to many |
| Policyholder asks for Quote | `policyholder_id` | one to many |
| Policyholder holds Policy | `policyholder_id` | one to many |
| Quote names Quoted driver | `quote_id` | one to many |
| Quote can become Policy | `quote_id` | one to one |
| Product is sold as Policy | `product_code` | one to many |
| Policy has Policy version | `policy_id` | one to many |
| Policy has Cover limit | `policy_id` | one to many |
| Policy covers Insured vehicle | `policy_id` | one to many |
| Policy covers Insured home | `policy_id` | one to many |
| Policy is charged through Premium movement | `policy_id` | one to many |
| Policy version is priced at Premium | not recorded | one to one |
| Policy earns Earned premium | `policy_id` | one to many |
| Policy is offered Renewal | `policy_id` | one to many |
| Vehicle model describes Insured vehicle | `vehicle_model_code` | one to many |
| Policy receives Claim | `policy_id` | one to many |
| Claim involves Claim party | `claim_id` | one to many |
| Claim is paid by Claim payment | `claim_id` | one to many |
| Claim is reserved by Claim reserve | `claim_id` | one to many |
| Claim payment counts towards Incurred claims | not recorded | many to one |
| Claim reserve counts towards Incurred claims | not recorded | many to one |
| Claim gets back Recovery | `claim_id` | one to many |
| Claim is priced by Repair estimate | `claim_id` = `ClaimId` | one to many |
| Claim is scored by Fraud score | `claim_id` | one to many |
| Claim is examined in Investigation | `claim_id` | one to many |
| Claim is shared through Reinsurance recovery | `claim_id` | one to many |
| Policy records Trip | `policy_id` | one to many |
| Trip includes Driving event | `trip_id` | one to many |
| Broker sells Policy | `broker_id` | one to many |
| Broker sends Broker submission | `broker_id` | one to many |
| Broker sends Broker statement | `broker_id` | one to many |
| Broker earns Commission line | `broker_id` | one to many |
| Premium movement pays Commission line | `transaction_id` = `premium_transaction_id` | one to many |
| Reinsurance treaty is paid Ceded premium | `treaty_id` | one to many |
| Reinsurance treaty returns Reinsurance recovery | `treaty_id` | one to many |
| Ledger account collects Journal line | `gl_account_code` | one to many |
| Postcode district is where Claim | `postcode_district` = `loss_district` | one to many |
| Policyholder has Support need | `policyholder_id` | one to many |
| Policyholder is contacted through Customer contact | `policyholder_id` | one to many |
| Claim is discussed in Customer contact | `claim_id` | one to many |
| Renewal is priced by Renewal price | `renewal_id` | one to one |
| Insured vehicle is reported through Vehicle submission | `vehicle_id` | one to many |
| Claim is settled by Claim decision | `claim_id` | one to one |
| Claim is worked on in Supplier job | `claim_id` | one to many |
| Supplier carries out Supplier job | `supplier_id` | one to many |
| Supplier job is charged on Supplier invoice | `job_id` | one to many |
| Claim needs Hire vehicle | `claim_id` | one to many |
| Broker works under Binding agreement | `broker_id` | one to many |
| Broker is checked by Broker review | `broker_id` | one to many |
| Policy is paid through Payment plan | `policy_id` | one to many |
| Payment plan is collected in Instalment | `plan_id` | one to many |
| Payment plan is chased by Payment message | `plan_id` | one to many |
| Policy is passed on in Flood cession | `policy_id` | one to one |
| Claim is supported by Claim document | `claim_id` | one to many |
| Claim is first reported on Claim form | `claim_id` | one to many |
| Broker reports Bordereau line | `broker_id` | one to many |
| Policy is listed on Bordereau line | `policy_id` | one to many |
| Comparison site click leads to Quote | `quote_id` | many to one |
| Journal is made up of Journal line | `journal_id` | one to many |
| Fraud score triggers Fraud referral | `score_id` | one to one |
| Policy version is set out in Policy schedule | not recorded | one to one |
| Policy is complained about in Complaint | `policy_id` | one to many |
| Product is priced in Quote | `product_code` | one to many |

### Agreed metrics

| Metric | Meaning | Defined in |
| --- | --- | --- |
| Claims acceptance rate | Claims accepted in full or in part over claims decided. | [`gold_claim_outcomes_by_peril`](../contracts/claims/claim_decisions/contracts/gold/gold_claim_outcomes_by_peril.yaml) |
| Refusals our records do not support | Storm claims turned down for no storm on a day the weather service recorded one. | [`gold_fact_claim_decision`](../contracts/claims/claim_decisions/contracts/gold/gold_fact_claim_decision.yaml) |
| Average days to decide | Days from report to decision. | [`gold_fact_claim_decision`](../contracts/claims/claim_decisions/contracts/gold/gold_fact_claim_decision.yaml) |
| Claims reported | Claims reported in the period. | [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) |
| Average claim cost | Incurred (paid plus open reserve) per claim, for claims with a loss in the period. | [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) |
| Average settlement time | Average days from report to closing, for claims closed in the period. | [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) |
| Fraud referral rate | Claims referred to the counter-fraud team over claims reported. | [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) |
| Claims paid | Claim payments in the period. | [`gold_fact_claim_payment`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim_payment.yaml) |
| Outstanding reserves | Open reserves at a month end (not summed over month ends). | [`gold_fact_claim_reserve_monthly`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim_reserve_monthly.yaml) |
| Loss ratio as at valuation | Claims incurred over premium earned, as known on one valuation date. Filter to one valued_on: summing across valuations counts a month more than once. | [`gold_fact_loss_ratio_as_at`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_as_at.yaml) |
| Paid loss ratio as at valuation | An alternative, not the agreed loss ratio: claims paid over premium earned. It leaves out outstanding reserves, so it reads lower while claims are still open. Filter to one valued_on. | [`gold_fact_loss_ratio_as_at`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_as_at.yaml) |
| Loss ratio | Claims incurred over premium earned: incurred on losses in the period over earned premium in the period. | [`gold_fact_loss_ratio_monthly`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml) |
| Claims frequency | Claims per policy-year of exposure: claims with a loss in the period over exposure earned in the period. | [`gold_fact_loss_ratio_monthly`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml) |
| Avoidable hire cost | Hire paid for after the repair was finished. | [`gold_fact_hire_vehicle`](../contracts/claims/supplier_network/contracts/gold/gold_fact_hire_vehicle.yaml) |
| Jobs nobody has started | Jobs not started 14 days after they were given to a supplier. | [`gold_fact_supplier_job`](../contracts/claims/supplier_network/contracts/gold/gold_fact_supplier_job.yaml) |
| Jobs invoiced twice | Jobs with the same amount invoiced more than once. | [`gold_fact_supplier_job`](../contracts/claims/supplier_network/contracts/gold/gold_fact_supplier_job.yaml) |
| Complaints open past 8 weeks | Complaints still open more than 56 days after they were received. | [`gold_fact_complaint`](../contracts/customer/crm/contracts/gold/gold_fact_complaint.yaml) |
| Complaints received | Complaints received. | [`gold_fact_complaint`](../contracts/customer/crm/contracts/gold/gold_fact_complaint.yaml) |
| Complaints resolved within 8 weeks | Of complaints resolved in the period, the share resolved within 56 days of receipt. | [`gold_fact_complaint`](../contracts/customer/crm/contracts/gold/gold_fact_complaint.yaml) |
| Complaints from customers with support needs | Complaints from customers who had already told us what they need. | [`gold_complaints_return`](../contracts/customer/customer_care/contracts/gold/gold_complaints_return.yaml) |
| Support needs not followed | Customers contacted in a way that ignored what they asked for. | [`gold_support_need_check`](../contracts/customer/customer_care/contracts/gold/gold_support_need_check.yaml) |
| Bordereaux not agreeing | Broker-months whose bordereau does not agree with its control slip. | [`gold_fact_bordereau_reconciliation`](../contracts/distribution/bordereaux/contracts/gold/gold_fact_bordereau_reconciliation.yaml) |
| Broker commission | Commission earned by brokers in the period, net of refunds. | [`gold_fact_commission`](../contracts/distribution/broker_portal/contracts/gold/gold_fact_commission.yaml) |
| Broker reviews overdue | Active brokers whose review is past its due date. | [`gold_broker_oversight`](../contracts/distribution/delegated_authority/contracts/gold/gold_broker_oversight.yaml) |
| Policies sold outside authority | Broker policies with no agreement in force or a risk above the limit. | [`gold_fact_authority_check`](../contracts/distribution/delegated_authority/contracts/gold/gold_fact_authority_check.yaml) |
| Combined ratio | Claims incurred, broker commission and operating expenses over earned premium. Under 100% is an underwriting profit. | [`gold_fact_underwriting_result_monthly`](../contracts/finance/general_ledger/contracts/gold/gold_fact_underwriting_result_monthly.yaml) |
| Cover stopped without help | Plans where cover stopped with no help offered first, or with under seven days of notice. | [`gold_fact_instalment_plan`](../contracts/finance/instalments/contracts/gold/gold_fact_instalment_plan.yaml) |
| Credit charged | What customers pay on top of the premium to spread it. | [`gold_fact_instalment_plan`](../contracts/finance/instalments/contracts/gold/gold_fact_instalment_plan.yaml) |
| Homes ceded that do not qualify | Homes built in 2009 or later that were passed to the flood scheme. | [`gold_flood_cession_check`](../contracts/finance/reinsurance_desk/contracts/gold/gold_flood_cession_check.yaml) |
| Reinsurance money not claimed | Share of claims the reinsurer owes that never came back. | [`gold_reinsurance_recovery_check`](../contracts/finance/reinsurance_desk/contracts/gold/gold_reinsurance_recovery_check.yaml) |
| Projections on incomplete data | Reserve estimates made from an extract that does not agree with the claims system. | [`gold_reserving_data_check`](../contracts/finance/reserving/contracts/gold/gold_reserving_data_check.yaml) |
| Vehicles missing from the database | Insured vehicles the national database never accepted. | [`gold_vehicle_database_check`](../contracts/policy/insured_vehicle_database/contracts/gold/gold_vehicle_database_check.yaml) |
| Loaded within seven days | Share of insured vehicles the database accepted within seven days of cover starting. | [`gold_vehicle_database_check`](../contracts/policy/insured_vehicle_database/contracts/gold/gold_vehicle_database_check.yaml) |
| Double-insured vehicles | Vehicle records covered by another policy on overlapping dates, for review. | [`gold_dim_vehicle_cover`](../contracts/policy/policy_admin/contracts/gold/gold_dim_vehicle_cover.yaml) |
| Earned premium | Premium earned over the period: each day in force earns the live version's annual premium / 365. | [`gold_fact_exposure_daily`](../contracts/policy/policy_admin/contracts/gold/gold_fact_exposure_daily.yaml) |
| Earned exposure | Policy-years of cover earned over the period. | [`gold_fact_exposure_daily`](../contracts/policy/policy_admin/contracts/gold/gold_fact_exposure_daily.yaml) |
| Gross written premium | Premium written in the period, including insurance premium tax, net of refunds. | [`gold_fact_premium`](../contracts/policy/policy_admin/contracts/gold/gold_fact_premium.yaml) |
| Renewals decided | Renewal invitations with an outcome (renewed or lapsed). | [`gold_fact_renewal`](../contracts/policy/policy_admin/contracts/gold/gold_fact_renewal.yaml) |
| Renewals retained | Renewal invitations the policyholder took up. | [`gold_fact_renewal`](../contracts/policy/policy_admin/contracts/gold/gold_fact_renewal.yaml) |
| Renewal retention | Renewed over renewed plus lapsed; pending invitations are left out. | [`gold_fact_renewal`](../contracts/policy/policy_admin/contracts/gold/gold_fact_renewal.yaml) |
| Quotes | Quotes returned. | [`gold_fact_quote`](../contracts/policy/quote_engine/contracts/gold/gold_fact_quote.yaml) |
| Quotes converted | Quotes that became a policy. | [`gold_fact_quote`](../contracts/policy/quote_engine/contracts/gold/gold_fact_quote.yaml) |
| Quote-to-sale rate | Quotes that became a policy over all quotes. | [`gold_fact_quote`](../contracts/policy/quote_engine/contracts/gold/gold_fact_quote.yaml) |
| Renewals priced above new business | Renewal invitations above the equivalent new business price. | [`gold_fact_renewal_price_check`](../contracts/policy/renewal_pricing/contracts/gold/gold_fact_renewal_price_check.yaml) |
| Amount overcharged at renewal | Yearly premium invited above the equivalent new business price. | [`gold_fact_renewal_price_check`](../contracts/policy/renewal_pricing/contracts/gold/gold_fact_renewal_price_check.yaml) |

### Where the ontology has gaps

- **Weather events** list the districts they hit, so they join to claims by district and date, not by a key. [`gold_fact_storm_impact`](../contracts/claims/claims_system/contracts/gold/gold_fact_storm_impact.yaml) holds that rule.
- **The fraud register** holds names and registrations, not policyholder numbers. No contract links it to a claim.
- **The ledger** has no policy number. It is compared with the policy system by day.
- **Complaints** name a policy, not a claim, so a complaint cannot yet be tied to the refusal that caused it.
- **Reserve projections** are made for a line and a month of loss. They join to claims by month, not by a key.
- **Submissions** can name a quote or a policy. Neither link is used in Gold yet.

Each gap is a question for the owning team.

## The story: "What is our real loss ratio?"

**1. The question.** Underwriting reports one loss ratio and Finance another. Open [`gold_fact_loss_ratio_monthly`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml): one row for each month, product and broker.

**2. Where the two halves come from.** Policy works out the premium earned each day a policy was in force. Claims works out what each loss has cost, paid and still reserved. Each `_domain.yaml` names the accountable owner.

**3. Which claims count.** [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) checks every claim against the policy version live on the day of the loss. A loss on a day with no cover is held back with the reason, so someone can decide.

**4. Does the premium add up?** [`gold_fact_bordereau_reconciliation`](../contracts/distribution/bordereaux/contracts/gold/gold_fact_bordereau_reconciliation.yaml) compares each broker's file with its control slip. One file does not match, and the row shows by how much.

**5. Is it complete?** [`gold_reinsurance_recovery_check`](../contracts/finance/reinsurance_desk/contracts/gold/gold_reinsurance_recovery_check.yaml) finds a share of a claim the reinsurer was never asked for, and [`gold_reserving_data_check`](../contracts/finance/reserving/contracts/gold/gold_reserving_data_check.yaml) finds a payment missing from the actuaries' extract.

**6. Were customers treated fairly?** A good ratio can hide wrong refusals. [`gold_fact_claim_decision`](../contracts/claims/claim_decisions/contracts/gold/gold_fact_claim_decision.yaml) finds a storm claim turned down on a day our own weather data shows a storm.

**7. Change it safely.** Finance wants recoveries taken off the cost of claims. That is a change to one contract, reviewed in a pull request, and both teams then read the same figure.

## What this is not

LakeCover is a reference project with synthetic data. It shows the pattern. It does not prove production performance, financial accuracy or regulatory compliance.
