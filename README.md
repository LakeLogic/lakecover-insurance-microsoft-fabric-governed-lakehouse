# LakeCover: a governed insurance lakehouse on Microsoft Fabric

**Two reports show two loss ratios. Which one belongs in the board report?**

One counts only the claims already paid. The other adds the money set aside for claims still open.
Both add up, but only one is the agreed figure.

LakeCover is a fictional UK motor and home insurer built with synthetic data. Follow a claim from
first report to loss ratio and see how data contracts govern what reaches a report.

[Quick start](#quick-start) · [Trace the loss ratio](#how-the-loss-ratio-is-calculated) · [Browse the contracts](contracts/)

## The business in one picture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/lakecover_ontology_dark.svg">
  <img alt="LakeCover business ontology: 12 concepts; Policy, Claim, Quote, Policyholder and Product have the most links" src="docs/images/lakecover_ontology_light.svg" width="760">
</picture>

*The core concepts and how they relate. Circle size shows how many Silver contracts hold each one.
The [business case](docs/business-case.md#business-ontology) defines each one and names its owner.*

## Architecture

| Domains | Source systems | Data contracts | Data products |
| ---: | ---: | ---: | ---: |
| 7 | 30 | 160 | 25 |

```mermaid
flowchart LR
    S["30 source systems<br/>CSV, JSON, XML, Excel, PDF, images"] --> B["Bronze<br/>58 contracts<br/>kept as sent"]
    B --> V["Silver<br/>60 contracts<br/>typed and checked"]
    V --> G["Gold<br/>42 contracts<br/>data products"]
    G --> R["Reports and AI agents"]
    V -. "row breaks a rule" .-> Q["Quarantine<br/>with the rule it broke"]
    G -. "row breaks a rule" .-> Q
```

Each domain has its own OneLake lakehouse: Customer, Policy, Claims, Distribution, Fraud, Finance and Reference.
Fabric pipelines run shared Spark notebooks, one pipeline per system. The
[Open Lakehouse Contract](https://github.com/LakeLogic/open-lakehouse-contract) defines the
specification. [LakeLogic Core](https://github.com/LakeLogic/LakeLogic) runs it.

## How the loss ratio is calculated

1. **Policy** works out the [premium earned](contracts/policy/policy_admin/contracts/gold/gold_fact_exposure_daily.yaml) for each day a policy was in force.
2. **Claims** checks [every claim](contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) against the policy version live on its loss date,
   then adds what was paid to the [reserve](contracts/claims/claims_system/contracts/silver/silver_claims_system_claim_reserve.yaml) still set aside.
3. The [loss ratio contract](contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml) divides the two, by month, product and broker.

**The agreed figure includes reserves.** The [paid only version](contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_as_at.yaml) is declared
beside it as an alternative, so nobody mistakes one for the other. It reads lower while claims are still open.

**Some claims are held back.** A claim with no cover on its loss date, or no known reserve, goes to
quarantine and is not in the ratio. In the sample data, one reserve arrives as the text `TBC`. Bronze
keeps it as sent, Silver quarantines it, and the claim keeps its last known reserve.
Read the quarantine table beside the ratio before signing it off.

The [data product walkthrough](docs/data-product-walkthrough.md) follows every step.

## Quick start

**Check the contracts, with no platform.** From the repository root:

```bash
pip install lakelogic
python platform/scripts/validate_release.py
```

**Run on Microsoft Fabric.** This uses paid compute. The input is synthetic, so no live source credentials are needed. You need:

- An isolated demo workspace that you administer, on a Fabric capacity.
- An authenticated Azure CLI (`az login`) and `pip install pyyaml requests`.
- Your workspace and lakehouse names in the [deployment target](platform/fabric/deploy/deployment_targets.json).
- Some pipelines reset layers or overwrite outputs. Keep them away from production tables.

```bash
python platform/fabric/deploy.py --workspace lakecover_dev --lakehouse lakecover
```

Then run **`pl_data_00_mesh_orchestrator`** in the workspace, with `generate_estate_first` set to true the first time.
This makes plain sample rows. For the loss ratio story, load the [realistic sample data](docs/implementation-guide.md#realistic-sample-data).

### Verify the run

Check the quarantine tables and the run log, then compare the two loss ratios:

```sql
SELECT product_code,
       SUM(incurred_claims) / NULLIF(SUM(earned_premium), 0) AS loss_ratio,
       SUM(paid_claims) / NULLIF(SUM(earned_premium), 0) AS paid_only
FROM lakecover_claims.gold.gold_fact_loss_ratio_as_at
WHERE is_latest_valuation = 1
GROUP BY product_code;
```

## Business definitions and AI agents

**Your team and AI agents work from the same contracts.**

[Claims](contracts/claims/_domain.yaml) declares its business concepts, how they relate, who owns them and
its service levels. Each table contract holds its fields, checks, personal data flags and agreed metrics.
An agent asked for the loss ratio can find the agreed calculation and trace its inputs.

LakeLogic Platform agents can propose changes through pull requests for a person to review. The agents are
separate from this repository. See [how AI agents work from it](docs/implementation-guide.md#how-ai-agents-work-from-it).

## Documentation

| Goal | Guide |
| --- | --- |
| Understand the business, its owners and every concept | [Business case](docs/business-case.md) |
| Run it, load realistic data and see what is untested | [Implementation guide](docs/implementation-guide.md) |
| Browse the source systems and data products | [Source systems](docs/implementation-guide.md#source-systems) · [Data products](docs/implementation-guide.md#data-products) |
| Add a source or adapt the design | [Architecture reference](docs/architecture-reference.md) · [Blueprint design](docs/blueprint.md) |
| Publish the Power BI report | [Report guide](docs/implementation-guide.md#sample-report) · [Report files](platform/reports/) |

The contracts have run on a laptop against the sample data. They have not been run on Microsoft Fabric yet.
Before production use, validate permissions, recovery, performance and business rules in your environment.
Review the [limitations](docs/implementation-guide.md#evidence-and-limitations).

<sub>A community reference from the LakeLogic team, not an official Microsoft product. No real insurer, broker, customer or vehicle appears here. [Apache 2.0 licensed](LICENSE).</sub>
