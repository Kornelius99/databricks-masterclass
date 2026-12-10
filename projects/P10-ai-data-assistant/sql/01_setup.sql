-- The assistant reads gold tables through its own service principal, with the least it needs.
CREATE SCHEMA IF NOT EXISTS workspace.sales_ai COMMENT 'Sales star schema behind the data assistant';

-- The assistant's identity can read the star schema and write only its log.
GRANT USE SCHEMA ON SCHEMA workspace.sales_ai TO `assistant-sp`;
GRANT SELECT ON TABLE workspace.sales_ai.fact_order_lines TO `assistant-sp`;
GRANT SELECT ON TABLE workspace.sales_ai.dim_product TO `assistant-sp`;
GRANT SELECT ON TABLE workspace.sales_ai.dim_store TO `assistant-sp`;
GRANT SELECT ON TABLE workspace.sales_ai.dim_customer TO `assistant-sp`;   -- needed for `segment`
GRANT MODIFY ON TABLE workspace.sales_ai.ops_assistant_log TO `assistant-sp`;

-- Defence in depth: even if every guard in the code failed, the platform masks personal data for the assistant.
CREATE OR REPLACE FUNCTION workspace.sales_ai.mask_pii(v STRING)
  RETURN CASE WHEN is_account_group_member('crm_team') THEN v ELSE NULL END;
ALTER TABLE workspace.sales_ai.dim_customer ALTER COLUMN full_name SET MASK workspace.sales_ai.mask_pii;
ALTER TABLE workspace.sales_ai.dim_customer ALTER COLUMN email SET MASK workspace.sales_ai.mask_pii;

CREATE TABLE IF NOT EXISTS workspace.sales_ai.ops_assistant_log (
  asked_at TIMESTAMP, user_name STRING, planner STRING, question STRING, decision STRING, category STRING,
  plan STRING, sql STRING, rows_returned BIGINT, latency_ms BIGINT
) COMMENT 'Every question, the plan, the SQL and the outcome';

-- On Databricks the same definitions can also live in a Unity Catalog metric view, so dashboards, Genie and this
-- assistant share one definition of revenue. Shape (generated from semantic/model.yml):
-- CREATE VIEW workspace.sales_ai.sales_metrics WITH METRICS LANGUAGE YAML AS $$
--   version: 0.1
--   source: workspace.sales_ai.fact_order_lines
--   joins: [{name: s, source: workspace.sales_ai.dim_store, on: source.store_id = s.store_id}, ...]
--   dimensions: [{name: region, expr: s.region}, ...]
--   measures: [{name: revenue, expr: "SUM(CASE WHEN status = 'completed' THEN quantity * unit_price * (1 - discount) END)"}, ...]
-- $$;
