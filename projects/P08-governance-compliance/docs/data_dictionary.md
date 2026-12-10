# Data dictionary · P08 claims governance

Classification decides who sees a column (see `policy/policy.yml`):

| Class | Clear for | Masked for | Everyone else |
|---|---|---|---|
| public | all five groups | – | no grant |
| internal | adjusters, fraud, analysts, engineers | – | NULL |
| confidential | adjusters, fraud | analysts, engineers | NULL |
| restricted | fraud | adjusters | NULL |

## silver_customers · owner claims-data-team · kept 7 years after `last_claim_date` · row filter on `region`

| Column | Type | Class | Mask | Meaning |
|---|---|---|---|---|
| customer_id | string | internal | – | Customer key, `K00001` |
| full_name | string | confidential | initials → `Y. A.` | Customer name |
| national_id | string | restricted | last4 → `***-**-4164` | Government ID |
| email | string | confidential | email → `***@mail.example` | Contact email |
| region | string | internal | – | north / south / east / west; drives the row filter |
| last_claim_date | date | internal | – | Latest `filed_date` of the customer; retention clock |

## silver_claims · owner claims-data-team · kept 7 years after `filed_date` · row filter on `region`

| Column | Type | Class | Mask | Meaning |
|---|---|---|---|---|
| claim_id | string | internal | – | Claim key |
| customer_id | string | internal | – | → silver_customers |
| region | string | internal | – | Region of the claim |
| claim_type | string | internal | – | auto / home / health / travel |
| amount | decimal(12,2) | confidential | round_1000 | Claimed amount |
| status | string | internal | – | open / approved / rejected / paid |
| filed_date | date | internal | – | Date the claim was filed; retention clock |
| adjuster_id | string | internal | – | Adjuster handling the claim |
| notes | string | restricted | redact → `[REDACTED]` | Free text; contains pasted emails and IDs |

## gold_claims_monthly · public · kept 10 years

| Column | Type | Meaning |
|---|---|---|
| month_start | date | First day of the month |
| region, claim_type | string | Grouping |
| claims | long | Number of claims |
| total_amount | decimal | Sum of `amount` |

## Operational tables

| Table | Written by | Columns |
|---|---|---|
| audit_access_log | `access.SecureReader` (locally; `system.access.audit` on Databricks) | event_time, user_name, groups, table_name, purpose, decision, rows_returned, columns_masked, columns_hidden, row_filter_applied |
| ops_retention_log | `retention.enforce` | table_name, run_date, retention_days, rows_deleted, run_at |
| user_attributes | identity provider sync (Databricks only) | user_name, attribute, value, updated_at |
