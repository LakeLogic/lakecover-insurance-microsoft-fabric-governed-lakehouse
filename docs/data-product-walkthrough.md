# Follow a data product

[Back to the README](../README.md)

**What is the loss ratio for each product, month by month?**

The answer needs two domains: Policy knows which terms applied on which day, and Claims knows what each loss cost. Each keeps its own contracts. One Gold table puts them side by side.

## The steps

| Step | Contract | What to look at |
| --- | --- | --- |
| 1 | [`silver_policy_admin_policy_version`](../contracts/policy/policy_admin/contracts/silver/silver_policy_admin_policy_version.yaml) | The dates each set of terms applied |
| 2 | [`gold_fact_exposure_daily`](../contracts/policy/policy_admin/contracts/gold/gold_fact_exposure_daily.yaml) | Premium earned for each day in force |
| 3 | [`silver_claims_system_claim`](../contracts/claims/claims_system/contracts/silver/silver_claims_system_claim.yaml) | Each claim as last changed |
| 4 | [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml) | The cover check and the cost of each claim |
| 5 | [`gold_fact_loss_ratio_monthly`](../contracts/claims/claims_system/contracts/gold/gold_fact_loss_ratio_monthly.yaml) | The two halves on one row |

## Query the result

One row is: one month, product and broker. DIRECT stands for business with no broker.

```sql
SELECT month, product_code, SUM(incurred_claims) / NULLIF(SUM(earned_premium), 0) AS loss_ratio
FROM lakecover_claims.gold.gold_fact_loss_ratio_monthly
GROUP BY month, product_code
ORDER BY month, product_code;
```

Change the lakehouse name for your deployment. A finished run does not prove the figures: check row counts and the quarantine tables.

## Try a reviewed change

Open [`gold_fact_claim`](../contracts/claims/claims_system/contracts/gold/gold_fact_claim.yaml). Incurred is what has been paid plus what is still reserved. Take recoveries off it on a branch, run the Claims pipeline in a demo environment, and compare the loss ratio.

Make the change on a branch and open a pull request. With LakeLogic Platform you can ask for it in plain English; it still arrives as a pull request that a person reviews.
