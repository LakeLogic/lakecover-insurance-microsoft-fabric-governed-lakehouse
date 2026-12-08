# LakeCover: A governed insurance lakehouse on Microsoft Fabric

**Do broker files and claims agree with the policy version that was live at the time, and what is the real loss ratio?**

A runnable reference project for reporting, analytics and AI, powered by LakeLogic and executable data contracts.

LakeCover, a fictional UK motor and home insurer · synthetic data. It sells directly, through brokers and through comparison sites. Life, health and commercial insurance are out of scope. No real insurer, broker, customer, vehicle or licence number appears anywhere in this repository; registrations use the reserved-looking `ZZ` prefix and licence numbers an `LKCVR` prefix.

**LakeLogic Core standardises ingestion, transformation, validation and materialisation through executable data contracts.** Schemas, ownership, quality rules, masking, retention and de-duplication sit with the processing definitions, so every source follows the same pattern.

[The full blueprint](docs/blueprint.md) is the design this repository was built from.

## What is in it

| | |
| --- | --- |
| Domains | Customer, Policy, Claims, Distribution, Fraud, Finance, plus Reference. One lakehouse per domain. |
| Systems | 20 source systems and one outbound return (`finance/regulator_return`) |
| Contracts | 112: 42 Bronze, 44 Silver, 26 Gold |
| Sources | CSV, JSON (weather events), NDJSON (quotes with nested drivers, telematics), XML (repair estimates), an Excel broker bordereau with a title block and footer, and PDF, image and Word documents read by extraction |
| Metrics | Gross written premium, Earned premium, Loss ratio, Combined ratio, Claims frequency, Average claim cost, Average settlement time, Quote-to-sale rate, Renewal retention, Fraud referral rate, Complaints resolved within 8 weeks, and supporting figures (Claims paid, Outstanding reserves, Broker commission, Earned exposure). Each name is owned by exactly one Gold contract. |
| Report | `platform/reports/`: a DirectQuery semantic model and a four-page underwriting report (Underwriting, Products & Brokers, Claims & Exceptions, Reconciliation), filtered by dates, line, product and broker |

## What you can learn

| Your focus | What to inspect |
| --- | --- |
| Underwriting | `fact_loss_ratio_monthly` and `fact_underwriting_result_monthly`: incurred claims over earned premium, month by month |
| Claims | Each claim checked against the policy version live on its loss date; payments against the sum insured for the peril |
| Distribution | Two broker bordereau layouts (CSV and Excel) mapped to one Silver shape and reconciled against the broker's control totals |
| Fraud | Scores, referrals and investigation reports joined to the claim |
| Governance | Licence numbers, registrations, injury details and trip locations classified; the policyholder dimension is SCD2; retention and erasure fields per contract |
| Platform delivery | Fabric data pipelines per system, a mesh orchestrator, and one variable library for every environment |

## Layout

| Path | What it holds |
| --- | --- |
| `contracts/<domain>/<system>/contracts/<layer>/` | The OLC contracts. `_domain.yaml` and `_system.yaml` register them. |
| `platform/fabric/` | Fabric items: data pipelines, notebooks, the variable library, `deploy.py`, the contract validator and structure tests |
| `platform/reports/` | Semantic model (TMDL) and report, with `make_report.py` and `deploy_to_fabric.py` |
| `platform/scripts/validate_release.py` | Static checks that run in CI without Fabric |
| `scripts/cover_data/` | The insurance data generator: planted problems, reconciliation and expected metric figures |
| `scripts/synthetic/` | Plain contract-shaped sample rows for every Bronze table |
| `docs/blueprint.md` | The design |

## Run the example

Before you start, you need:

- A Fabric capacity and a workspace you administer (or one `deploy.py` may create).
- `az login` as that workspace's admin, and `pip install pyyaml requests`.
- A budget for capacity usage.

Landing paths name no workspace: every `_system.yaml` lands files at
`abfss://{project_root}@onelake.dfs.fabric.microsoft.com/{domain_catalog_prefix}_{domain}.Lakehouse/Files/landing/{system}`,
and the variable library supplies `project_root` and the prefix per environment.

```bash
cd platform/fabric
python deploy.py --workspace <workspace> --lakehouse <lakehouse> [--capacity <guid>]
```

Then run **`pl_data_00_mesh_orchestrator`**. It seeds each system's landing folder with sample rows generated from its Bronze contract, then runs every system's Bronze, Silver and Gold in dependency order.

**Check parameters before running or rerunning:** demo pipelines can reset selected layers. Do not run reset-oriented pipelines against production tables.

### Generate the insurance data

The contract seed gives every table plain sample rows. For the planted problems and the expected figures, use the insurance generator:

```bash
cd scripts/cover_data
python -m generators.generate --scale demo --out ../../data      # 91 days ending 2026-11-30
python -m pytest tests -q
```

Scales: `demo` (200 policyholders), `integration` (2,000) and `benchmark` (20,000 policyholders, about 3,000 claims). The same seed reproduces the same files. `data/manifest.json` lists each planted problem with its keys and expected outcome, the expected metric figures and the reconciliation results.

Files land as `data/landing/<domain>/<system>/<table>/y_YYYY/m_MM/d_DD/h_HH/`, the layout every Bronze contract reads. To run them on Fabric, copy each `<system>/<table>/` folder into `Files/landing/<system>/<table>/` of that domain's lakehouse, then run the system pipelines (or the orchestrator).

### Planted problems

| # | Problem | Where it is caught |
| --- | --- | --- |
| 1 | A claim dated before its policy started | Quarantined in `fact_claim` |
| 2 | A loss date outside every version of the policy's cover (a loss while cover was live, reported after cancellation, passes) | Quarantined in `fact_claim` |
| 3 | A windscreen payment larger than the sum insured | Quarantined in `fact_claim_payment` |
| 4 | Two policies covering the same vehicle on the same dates | Kept and flagged in `dim_vehicle_cover` |
| 5 | A broker bordereau with a renamed column | Every line of that file quarantined in Silver |
| 6 | A quoted driver aged 15 | Quarantined in Silver |
| 7 | A telematics trip at 400 mph | Quarantined in Silver |
| 8 | A vehicle registration typed into a claim note | Quarantined in Silver |
| 9 | A bordereau total that does not match its lines | Flagged `total_mismatch` in `fact_bordereau_reconciliation` |

## Check it without Fabric

```bash
python platform/scripts/validate_release.py
python platform/fabric/olc/validate_contracts.py     # needs lakelogic
python -m pytest platform/fabric/tests -q
```

## Not covered

- Nothing here has run end to end on Fabric yet. Silver SQL uses Spark functions (`RLIKE`, `LATERAL VIEW`, `FROM_JSON`).
- A registration in a claim note is quarantined, not masked in place.
- The integration scale writes more data, not yet the restart, late and resent files the blueprint describes.
- Image documents need Pillow; without it the generator skips them.

This repository is [Apache 2.0 licensed](LICENSE); retain the required notices when reusing it.

## How to deploy

`.github/workflows/lakehouse.yml` is this repository's one pipeline. On every pull request and every push to `main` it validates the project and scans it for secrets. A merge to `main` deploys to `dev`. `prod` deploys only by hand (Actions, Lakehouse, Run workflow), and only after a required reviewer approves it - **once you add that approval below. Until then it deploys without waiting.**

Before the first deploy, set up one Microsoft Entra app registration per environment. The pipeline signs in as it with GitHub's own short-lived token, so no password is stored anywhere.

1. Once per tenant, a Fabric administrator turns on **Service principals can call Fabric public APIs** (Admin portal → Tenant settings → Developer settings; older tenants call it *Service principals can use Fabric APIs*), for everyone or for a security group holding these app registrations.
2. Create one Fabric workspace per environment (`dev`, `prod`) on a capacity. The deploy creates the lakehouse and every item inside the workspace, but not the workspace itself.
3. In Microsoft Entra ID, register an app for `dev`. Under Certificates & secrets → **Federated credentials**, add one for GitHub Actions: organization and repository `LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse`, entity **Environment**, name `dev` (subject `repo:LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse:environment:dev`, audience `api://AzureADTokenExchange`). Then give that app's service principal the **Admin** role on the `dev` Fabric workspace, and on no other.
4. In Microsoft Entra ID, register an app for `prod`. Under Certificates & secrets → **Federated credentials**, add one for GitHub Actions: organization and repository `LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse`, entity **Environment**, name `prod` (subject `repo:LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse:environment:prod`, audience `api://AzureADTokenExchange`). Then give that app's service principal the **Admin** role on the `prod` Fabric workspace, and on no other.
5. In `LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse`: Settings → Environments → **New environment** `dev`. Add the variables `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` (that app's application ID), `FABRIC_WORKSPACE` (the `dev` workspace's name) and `FABRIC_LAKEHOUSE` (the lakehouse name, or with a lakehouse per domain the prefix of each one).
6. In `LakeLogic/lakecover-insurance-microsoft-fabric-governed-lakehouse`: Settings → Environments → **New environment** `prod`. Add the variables `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` (that app's application ID), `FABRIC_WORKSPACE` (the `prod` workspace's name) and `FABRIC_LAKEHOUSE` (the lakehouse name, or with a lakehouse per domain the prefix of each one). Tick **Required reviewers** and add the people who approve a production deploy: GitHub creates an environment on its first run **without reviewers**, so without this `prod` deploys with no approval. On a private repository GitHub offers required reviewers only on its paid plans (Team or Enterprise); on the Free plan there is no approval to add.

The deploy runs `platform/fabric/deploy.py --environment <env>`: it creates the lakehouses if missing, uploads the contracts, and creates or updates the notebooks and pipelines. The pipelines then run as that environment, against its lakehouse.

If your security team has not set up federation yet, add an environment secret `AZURE_CLIENT_SECRET` (a client secret for the same app) instead of the federated credential; the pipeline then signs in with it.

Until an environment has its variables, its deploy fails and says which are missing; validation and the secret scan still run. LakeLogic does not store these credentials.
