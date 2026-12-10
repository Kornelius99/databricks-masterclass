# Project specifications

## Built projects

All ten are built and tested: **157 acceptance tests**, run on every push by [`.github/workflows/projects.yml`](../.github/workflows/projects.yml).
Each one plants the problems real data has, and its tests prove the pipeline finds them.

| # | Project | Level | You learn | Headline result | Tests |
|---|---|---|---|---|---|
| P01 | [Retail sales lakehouse](../projects/P01-retail-sales-lakehouse) | Beginner | Medallion layers, quarantine, idempotent daily loads | Gold revenue = silver revenue; reruns don't double | 6 |
| P02 | [Telecom commission platform](../projects/P02-telecom-commission-platform) | Beginner → intermediate | MERGE, SCD2, rules tables, reconciliation | Commission uses the agent's team on the sale date | 10 |
| P03 | [Banking transactions](../projects/P03-banking-transactions-monitoring) | Intermediate | Late data, balances, AML-style alerts, core reconciliation | 394/400 balances match; all 6 breaks traced to one lost transaction | 12 |
| P04 | [Real-time e-commerce](../projects/P04-realtime-ecommerce-streaming) | Intermediate | Structured Streaming, exactly-once, watermarks | Exact history vs live view: the 95-minute-late order shown | 11 |
| P05 | [Healthcare PII standardisation](../projects/P05-healthcare-pii-standardisation) | Intermediate → advanced | Peppered keys, patient matching, masks, erasure | 147 records → 122 patients; small cells suppressed | 10 |
| P06 | [Legacy warehouse migration](../projects/P06-legacy-warehouse-migration) | Advanced | JDBC extract, translation, reconciliation framework | 23/23 checks pass; the recon found 4 real migration bugs | 14 |
| P07 | [Multi-cloud lakehouse](../projects/P07-multicloud-lakehouse) | Architect | Terraform on 3 clouds, bundles, OIDC CI, DR with CDF | Same code on Azure, AWS, GCP; DR verified by checksum | 20 |
| P08 | [Governance and compliance](../projects/P08-governance-compliance) | Senior / lead | Policy as code → UC grants, masks, row filters; audit; retention | 0 hand-written grants; PII scan found 84 identifiers in free text | 19 |
| P09 | [Churn prediction](../projects/P09-churn-prediction) | Advanced AI | Point-in-time features, leakage guard, MLflow champion gate, drift | Calibrated model +3,130 vs −12,755 for a similar-AUC one | 15 |
| P10 | [AI data assistant](../projects/P10-ai-data-assistant) | Advanced AI | Semantic layer, plan-not-SQL, guardrails, golden-set eval | 0 wrong answers vs 20/22 wrong with raw-column definitions | 40 |

Every project folder has the same layout:

```
README.md            business problem, architecture, real results, planted problems -> test that catches each
INTERVIEW.md         two-minute story, CV bullets, interview questions with answers
src/<package>/       generator (synthetic data with planted problems) + pipeline
tests/               acceptance tests: the project is finished when these pass
sql/                 setup, reports and checks for Databricks SQL
deploy/              Databricks Asset Bundle (databricks.yml, resources/job.yml, run_job.py)
docs/                data dictionary (+ runbooks where relevant)
```

---

## Original specifications
## 1. Retail sales lakehouse · Beginner
**Business problem:** a chain of shops sends daily sales as CSV and its product catalogue as JSON. Managers want daily revenue by store and category.
**Data:** `sales_YYYYMMDD.csv` (order_id, store_id, product_id, qty, price, sold_at), `products.json`, `stores.csv`.
**Build:**
- Bronze: load raw files as-is, adding the source file name and load time.
- Silver: cast types, drop exact duplicates, reject rows with qty ≤ 0 or unknown product.
- Gold: daily revenue by store and category; a SQL dashboard with 3 charts.

**Acceptance checks:** gold revenue = silver revenue; rejected rows are counted and kept in a quarantine table; re-running a day doesn't double the numbers.
**Skills:** reading CSV/JSON, medallion layers, basic data quality, Databricks SQL dashboards.

## 2. Telecom sales and commission platform · Beginner to intermediate
**Business problem:** the P01 sales team at scale. Agents sell mobile and broadband, and commission must be right every month.
**Data:** orders (with duplicates, cancellations, pending orders and orphan agents), agents (agents change team), commission rules by campaign and date.
**Build:**
- Incremental load of new orders only.
- Deduplication by latest update.
- SCD Type 2 history for agents, so commission uses the agent's team at the time of the sale.
- Commission calculated from a rules table, never hard-coded.

**Acceptance checks:** source total = report total + unassigned; no agent paid twice for one order; changing a rule needs no code change.
**Skills:** MERGE, SCD2, window functions, reconciliation.

## 3. Banking transactions · Intermediate
**Business problem:** produce daily account balances and flag suspicious activity for review.
**Data:** accounts, transactions (debits, credits, reversals, transactions arriving a day late), a daily balance file from the core system.
**Build:**
- Validation rules: currency, amount sign, known account.
- Daily balances that include late transactions.
- Rule-based flags: very large amounts, many small transfers in a short time, activity on a dormant account.
- A reconciliation against the core system's balance file.

**Acceptance checks:** computed balances match the core file (or each difference is explained); flags are reproducible; every rejected row has a reason.
**Skills:** window functions, late-arriving data, idempotent daily loads, audit columns.

## 4. Real-time e-commerce orders · Intermediate
**Business problem:** show orders per minute and revenue in near real time, and keep an exact history.
**Data:** an order event stream (created, paid, shipped, cancelled) with duplicate and out-of-order events.
**Build:**
- Kafka (local) into Structured Streaming into Delta.
- Watermarks for late events.
- Exactly-once writes using checkpoints.
- A live gold table and dashboard.

**Acceptance checks:** restarting the stream creates no duplicates; late events within the watermark are counted; stream totals = batch recount.
**Skills:** Structured Streaming, checkpoints, watermarks, foreachBatch/MERGE. Builds on the existing RideFlow Kafka → Spark → Delta series.

## 5. Healthcare operations (synthetic data) · Intermediate
**Business problem:** report hospital admissions and waiting times while protecting personal data.
**Data:** synthetic patients, admissions, departments, codes from different source systems.
**Build:**
- Standardise codes and dates from several sources.
- Mask or hash personal fields.
- Unity Catalog: separate access for analysts (masked) and a care team (full).

**Acceptance checks:** analysts can't see personal fields (tested with their role); waiting-time KPIs match a hand-checked sample.
**Skills:** standardisation, PII handling, column masks, row filters, grants.

## 6. Legacy warehouse migration · Advanced
**Business problem:** move an old SQL Server–style warehouse to the lakehouse without changing any report numbers.
**Data:** an existing star schema (fact_sales, dim_customer, dim_product, dim_date) plus the legacy reports' outputs.
**Build:**
- Rebuild the dimensional model in Delta, keeping history.
- Migrate the ETL logic.
- A source-to-target reconciliation framework: row counts, sums and checksums per table and per day.

**Acceptance checks:** every legacy report reproduces exactly; reconciliation runs automatically and fails loudly.
**Skills:** dimensional modelling, SCD, migration planning, reconciliation at scale.

## 7. Multi-cloud lakehouse · Architect
**Business problem:** the same platform has to run on Azure, AWS and GCP (for example after an acquisition).
**Build:**
- One pipeline codebase deployed to all three clouds with Databricks Asset Bundles and Terraform.
- Storage on ADLS Gen2, S3 and GCS; identity through Entra ID, IAM and GCP IAM.
- Secrets in Key Vault, Secrets Manager and Secret Manager.

**Acceptance checks:** identical gold outputs on all three clouds; no secrets in code; a written DR and cost comparison.
**Skills:** IaC, identity, networking basics, environment promotion, cost comparison.

## 8. Governance and compliance · Advanced
**Business problem:** an auditor asks who can see what, where each number comes from, and who accessed sensitive data.
**Build:**
- Unity Catalog structure: catalogs per environment, schemas per domain.
- Role-based grants, column masks, row filters.
- Lineage screenshots and an access-audit report from system tables.

**Acceptance checks:** a role matrix document matches the real grants (verified by a script); the audit query answers "who read table X last week".
**Skills:** Unity Catalog, RBAC, system tables, documenting governance.

## 9. Churn prediction · Advanced AI
**Business problem:** predict which telecom customers are likely to leave next month.
**Data:** synthetic customers, usage, billing and support tickets.
**Build:**
- A feature table.
- A baseline model, then a better one, both tracked in MLflow.
- A registered model with batch scoring into a gold table.

**Acceptance checks:** no data leakage (features use only the past); metrics logged for every run; scoring is repeatable.
**Skills:** feature engineering, MLflow tracking and registry, model serving basics.

## 10. AI data assistant · Advanced AI
**Business problem:** let managers ask questions in plain English about governed gold data.
**Build:**
- Curated gold tables with clear descriptions.
- A Genie space and/or vector search over documentation.
- An evaluation set of questions with known answers.
- Guardrails so the assistant only uses governed data.

**Acceptance checks:** at least 90% of evaluation questions answered correctly; answers respect the user's permissions; failures are logged.
**Skills:** semantic layer design, Genie, vector search, evaluation, guardrails.
