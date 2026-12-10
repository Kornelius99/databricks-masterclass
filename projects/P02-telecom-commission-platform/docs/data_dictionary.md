# Data dictionary · P02 Telecom commission platform

## Landing
| File | Columns |
|---|---|
| `agents/agents_YYYYMMDD.csv` | agent_id, agent_name, team, region (full list, weekly) |
| `orders/orders_YYYYMMDD.csv` | order_id, agent_id, product, plan_value, order_date, status, updated_at (new and changed orders) |
| `commission_rules.csv` | rule_id, product, team (`*` = any), valid_from, valid_to, rate_pct, flat_amount, priority, campaign |

## dim_agent (SCD Type 2, grain: one row per agent version)
| Column | Meaning |
|---|---|
| agent_id | Business key |
| agent_name, team, region | Tracked attributes; a change creates a new version |
| attr_hash | SHA-256 of the tracked attributes, for cheap change detection |
| valid_from | First day this version applies (inclusive) |
| valid_to | First day it no longer applies (exclusive); `9999-12-31` while current |
| is_current | Exactly one `true` per agent |

## silver_orders (grain: one row per order, latest version)
order_id (key), agent_id, product, plan_value decimal(10,2), order_date date, status (`pending`, `completed`, `cancelled`), updated_at timestamp, _source_file.

## fact_commission (grain: one row per paid order)
order_id (unique), agent_id, agent_name, team_at_sale, product, order_date, plan_value, rule_id, campaign, commission decimal(10,2).
Commission = `flat_amount` if set, otherwise `plan_value × rate_pct / 100`, rounded to 2 decimals.

## gold_unassigned_orders
Completed orders that could not be paid, with `unassigned_reason`: `unknown_agent`, `no_matching_rule`, `ambiguous_rule`.

## gold_commission_monthly (grain: month × agent × team at sale)
month (`yyyy-MM`), agent_id, agent_name, team_at_sale, orders, sales_value, commission.

## ops_ingested_files
file_name, kind (`agents` / `orders`), rows, ingested_at. The pipeline skips any file already listed here.
