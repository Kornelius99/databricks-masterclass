# Data dictionary · P10 sales data assistant

## Star schema

| Table | Grain | Columns |
|---|---|---|
| fact_order_lines | order line | order_id, line_no, order_date, customer_id, product_id, store_id, channel (online / store), quantity, unit_price, discount (0 / 0.1 / 0.2), status (completed / cancelled / returned; same for every line of an order) |
| dim_product | product (60) | product_id, product_name, category (6), brand (12), list_price |
| dim_store | store (12) | store_id, store_name, city, region (north / south / east / west) |
| dim_customer | customer (800) | customer_id, **full_name**, **email** (personal data: never returned, masked in Unity Catalog), segment (consumer / business / student), home_region |

## Certified metrics (`semantic/model.yml`)

| Metric | Definition | Owner | Common wrong version |
|---|---|---|---|
| revenue | Σ quantity × unit_price × (1 − discount), completed orders | finance | Σ quantity × unit_price over all lines: +18.7% in Nov 2026 |
| orders | COUNT(DISTINCT order_id), completed | finance | COUNT(*) of lines: 3,168 instead of 1,092 in Nov 2026 |
| units | Σ quantity, completed | operations | includes cancelled orders |
| aov | revenue ÷ orders | finance | AVG(line amount) |
| customers | distinct customers with a completed order | crm | anyone who ever placed an order |
| returned_orders | COUNT(DISTINCT order_id), returned | operations | returned lines |
| return_rate | returned ÷ (completed + returned) orders | operations | per line, cancelled in the base |

## Dimensions

month, quarter, year (from order_date) · region, city, store (dim_store) · channel · category, brand, product (dim_product) · segment (dim_customer). Filterable: region, city, channel, category, brand, segment; their values are read from the data at start-up.

## ops_assistant_log

| Column | Meaning |
|---|---|
| asked_at, user_name, planner | when, who, rules or claude |
| question | the text as asked |
| decision, category | answer / clarify / refuse / error; reason (injection, dml, pii, out_of_scope, unsupported, ambiguous, invalid_plan, sql_rejected) |
| plan | the validated plan as JSON |
| sql | the compiled SQL that ran |
| rows_returned, latency_ms | result size and end-to-end time |
