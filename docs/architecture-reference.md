# Architecture and reference

[Back to the README](../README.md)

Every table is defined once, in a contract. People, AI agents and the pipeline all read that contract.

## The estate

| Domain | System | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| Claims | claim decisions | 1 | 1 | 2 |
| Claims | claims system | 5 | 5 | 6 |
| Claims | fnol | 2 | 2 | 0 |
| Claims | repair network | 1 | 1 | 0 |
| Claims | supplier network | 4 | 4 | 2 |
| Claims | telematics | 2 | 2 | 1 |
| Customer | crm | 4 | 4 | 2 |
| Customer | customer care | 2 | 2 | 2 |
| Distribution | bordereaux | 3 | 3 | 2 |
| Distribution | broker portal | 3 | 3 | 2 |
| Distribution | comparison sites | 1 | 1 | 0 |
| Distribution | delegated authority | 2 | 2 | 2 |
| Finance | general ledger | 2 | 2 | 3 |
| Finance | instalments | 3 | 3 | 1 |
| Finance | regulator return | 0 | 0 | 1 |
| Finance | reinsurance | 3 | 3 | 0 |
| Finance | reinsurance desk | 1 | 1 | 2 |
| Finance | reserving | 1 | 1 | 2 |
| Fraud | fraud register | 1 | 1 | 0 |
| Fraud | fraud scoring | 1 | 2 | 0 |
| Fraud | investigations | 1 | 1 | 0 |
| Policy | insured vehicle database | 1 | 1 | 1 |
| Policy | policy admin | 8 | 8 | 6 |
| Policy | policy documents | 1 | 1 | 0 |
| Policy | quote engine | 1 | 2 | 1 |
| Policy | renewal pricing | 1 | 1 | 1 |
| Reference | internal | 0 | 0 | 1 |
| Reference | postcode risk | 1 | 1 | 1 |
| Reference | vehicle register | 1 | 1 | 1 |
| Reference | weather | 1 | 1 | 0 |

Bronze holds files as received. Silver holds typed, cleaned and checked rows. Gold holds facts, dimensions and products. Storage is one lakehouse per domain. A row that fails a rule goes to the domain's `quarantine` tables with the rule it broke.

## Run order

The orchestrator runs one system at a time. A system runs after every system it reads from.

| Step | System | Runs |
| --- | --- | --- |
| 1 | Reference / internal | Every layer |
| 2 | Reference / vehicle register | Every layer |
| 3 | Reference / postcode risk | Every layer |
| 4 | Reference / weather | Every layer |
| 5 | Customer / crm | Every layer |
| 6 | Policy / policy admin | Every layer |
| 7 | Policy / quote engine | Every layer |
| 8 | Policy / policy documents | Every layer |
| 9 | Distribution / broker portal | Every layer |
| 10 | Distribution / bordereaux | Every layer |
| 11 | Distribution / comparison sites | Every layer |
| 12 | Fraud / fraud scoring | Every layer |
| 13 | Fraud / fraud register | Every layer |
| 14 | Fraud / investigations | Every layer |
| 15 | Claims / claims system | Every layer |
| 16 | Claims / fnol | Every layer |
| 17 | Claims / telematics | Every layer |
| 18 | Claims / repair network | Every layer |
| 19 | Finance / general ledger | Every layer |
| 20 | Finance / reinsurance | Every layer |
| 21 | Finance / regulator return | Every layer |
| 22 | Claims / claim decisions | Every layer |
| 23 | Claims / supplier network | Every layer |
| 24 | Customer / customer care | Every layer |
| 25 | Distribution / delegated authority | Every layer |
| 26 | Finance / instalments | Every layer |
| 27 | Finance / reinsurance desk | Every layer |
| 28 | Finance / reserving | Every layer |
| 29 | Policy / insured vehicle database | Every layer |
| 30 | Policy / renewal pricing | Every layer |

### What reads across systems

| System | Reads from |
| --- | --- |
| Claims / claim decisions | Claims / claims system, Policy / policy admin, Reference / weather |
| Claims / claims system | Policy / policy admin, Fraud / fraud scoring, Reference / weather |
| Claims / supplier network | Claims / claims system |
| Claims / telematics | Claims / claims system |
| Customer / customer care | Policy / policy admin, Customer / crm |
| Distribution / bordereaux | Policy / policy admin |
| Distribution / delegated authority | Policy / policy admin, Distribution / bordereaux, Distribution / broker portal |
| Finance / general ledger | Policy / policy admin, Claims / claims system, Distribution / broker portal |
| Finance / instalments | Policy / policy admin |
| Finance / regulator return | Finance / general ledger |
| Finance / reinsurance desk | Policy / policy admin, Reference / postcode risk, Claims / claims system, Finance / reinsurance |
| Finance / reserving | Claims / claims system, Policy / policy admin |
| Policy / insured vehicle database | Policy / policy admin |
| Policy / quote engine | Policy / policy admin |
| Policy / renewal pricing | Policy / policy admin |

## Where things live

| Path | What it holds |
| --- | --- |
| `contracts/<domain>/_domain.yaml` | Owner, service levels, data products, concepts and relationships |
| `contracts/<domain>/<system>/_system.yaml` | Storage, write strategy and the list of contracts |
| `contracts/<domain>/<system>/contracts/<layer>/` | One contract per table |
| `platform/fabric/` | What deploys and runs the contracts on Microsoft Fabric |
| `platform/reports/` | Power BI semantic model and report |
| `docs/` | These guides |

Settings are inherited: domain, then system, then contract. Each level overrides the one above.

## Naming

| Item | Pattern | Example |
| --- | --- | --- |
| Contract | `<layer>_<system>_<entity>` | `silver_claim_decisions_claim_decision` |
| Gold | `gold_dim_`, `gold_fact_` | `gold_fact_claim_decision` |
| Pipeline | `pl_data_<domain>_<system>` | `pl_data_claims_claim_decisions` |
| Added columns | `_lakelogic_*` | `_lakelogic_run_id` |

## Add a source system

1. Copy a `_system.yaml` to `contracts/<domain>/<system>/` and set its storage.
2. Add Bronze, Silver and Gold contracts, and list each with its `depends_on`.
3. Copy a data pipeline in `platform/fabric` and change the domain and system.
4. Add it to the mesh orchestrator after the systems it reads.
5. Run `python platform/scripts/validate_release.py`.
