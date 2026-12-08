# Synthetic data generator bundle (LakeLogic Synthetic v2)

Source: the LakeCover contracts in this repository (hand-built, not a Studio export)
Generator: lakelogic DataGenerator (2.9.4 when this bundle was written)

## Fidelity profile: contract-derived

This bundle ships a **deterministic seeded generator**, not synthetic rows. It was built
from the contract **schemas only** — **no production rows were read** — so it can be shared
freely: no synthetic data crosses a boundary until *you* run `generate.py` locally.

Values are contract-derived: the generator uses semantic hints from column names (email,
name, phone, address, ...) and type-correct fakes otherwise. This is NOT profile- or
sample-informed fidelity (those are later, separately-governed modes); no distribution or
value from your production data informs these fakes.

## Permanent synthetic classification

Every artifact produced by this bundle is **synthetic, permanently** (ADR-0011 decision 6:
synthetic is not the same as anonymised). Do not re-classify generated data as production.

## PII / masked columns

Columns flagged `pii` / `sensitive` in the contracts carry a `masking` strategy. Run the
generated frames through `lakelogic.DataProcessor(<contract>).run(df)` to apply masking by
construction (`redact` -> `***REDACTED***`, `hash` -> pseudonym). The generator emits
semantically-shaped fakes for these columns; it never emits a real identifier.

## Staged rollout (use synthetic BEFORE real data)

Run any exported pipeline against THIS synthetic data first, staged:
`dry_run` -> `ddl_only` -> `live` — validate the design on synthetic before pointing it at
production. Injected-invalid rows (`invalid_ratio=0.0`) let you prove your
quality gates quarantine bad rows.

## Contents

  - `generate.py` — the standalone generator (needs `pip install lakelogic`)
  - `config.json` — the pinned config (seed, rows, window, relationships)
  - `contracts/*.yaml` — the contracts (deterministically serialized, once; the canonical source of truth)

## Config

  - seed: 7
  - rows_per_table: 100
  - invalid_ratio: 0.0
  - window: 2026-09-01T00:00:00 .. 2026-12-01T00:00:00

This bundle gives every table plain contract-shaped rows. For the insurance story (planted problems, reconciliation, expected metric figures) use `scripts/cover_data/` instead.

## Tables (Bronze; Silver and Gold are built from them)

  - bronze_bordereaux_bordereau_control
  - bronze_bordereaux_bordereau_harbourside
  - bronze_bordereaux_bordereau_northgate
  - bronze_broker_portal_broker
  - bronze_broker_portal_commission
  - bronze_broker_portal_submission
  - bronze_claims_system_claim
  - bronze_claims_system_claim_party
  - bronze_claims_system_claim_payment
  - bronze_claims_system_claim_reserve
  - bronze_claims_system_recovery
  - bronze_comparison_sites_comparison_click
  - bronze_crm_address
  - bronze_crm_complaint
  - bronze_crm_consent
  - bronze_crm_policyholder
  - bronze_fraud_register_register_entry
  - bronze_fraud_scoring_fraud_score
  - bronze_general_ledger_gl_account
  - bronze_general_ledger_journal_entry
  - bronze_policy_admin_cover
  - bronze_policy_admin_insured_property
  - bronze_policy_admin_insured_vehicle
  - bronze_policy_admin_policy
  - bronze_policy_admin_policy_version
  - bronze_policy_admin_premium_transaction
  - bronze_policy_admin_product
  - bronze_policy_admin_renewal
  - bronze_postcode_risk_postcode_risk
  - bronze_quote_engine_quote
  - bronze_reinsurance_ceded_premium
  - bronze_reinsurance_reinsurance_recovery
  - bronze_reinsurance_treaty
  - bronze_repair_network_repair_estimate
  - bronze_telematics_driving_event
  - bronze_telematics_trip
  - bronze_vehicle_register_vehicle_model
  - bronze_weather_weather_event
