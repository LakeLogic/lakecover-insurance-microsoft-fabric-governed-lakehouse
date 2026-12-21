# Deploy from GitHub

[Back to the README](../README.md)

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
