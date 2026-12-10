-- Unity Catalog objects for the churn project. Models live in UC too: <catalog>.<schema>.churn_model
CREATE SCHEMA IF NOT EXISTS workspace.churn COMMENT 'Churn features, labels, scores and monitoring';
CREATE VOLUME IF NOT EXISTS workspace.churn.landing COMMENT 'Raw daily exports from billing, network and CRM';

-- Features and labels are separate: features are ready on the 1st, labels 30 days later.
CREATE TABLE IF NOT EXISTS workspace.churn.features_customer_monthly (
  customer_id STRING NOT NULL, as_of DATE NOT NULL,
  tenure_days INT, plan STRING, monthly_fee DOUBLE, contract STRING, autopay STRING, region STRING,
  minutes_30d DOUBLE, data_gb_30d DOUBLE, usage_trend DOUBLE, active_days_30d BIGINT, days_since_last_use INT,
  tickets_30d BIGINT, tickets_90d BIGINT, network_tickets_90d BIGINT, failed_payments_90d BIGINT,
  CONSTRAINT features_pk PRIMARY KEY (customer_id, as_of) RELY      -- a primary key makes it a feature table
) CLUSTER BY (as_of) COMMENT 'One row per active customer per month. Only data dated before as_of';

CREATE TABLE IF NOT EXISTS workspace.churn.labels_churn_30d (
  customer_id STRING NOT NULL, as_of DATE NOT NULL, churned_30d INT NOT NULL
) CLUSTER BY (as_of) COMMENT '1 = cancelled in [as_of, as_of + 30 days). Written only when the window is complete';

CREATE TABLE IF NOT EXISTS workspace.churn.gold_churn_scores (
  customer_id STRING, as_of DATE, churn_probability DOUBLE, risk_rank INT, risk_band STRING, expected_value DOUBLE,
  call BOOLEAN, model_version INT, plan STRING, monthly_fee DOUBLE, contract STRING, tickets_30d DOUBLE, usage_trend DOUBLE,
  scored_at TIMESTAMP
) CLUSTER BY (as_of) COMMENT 'Monthly scores and the retention call list. Rerun replaces one as_of';

-- The retention team reads scores, never features or raw usage.
GRANT USE SCHEMA ON SCHEMA workspace.churn TO `retention_team`;
GRANT SELECT ON TABLE workspace.churn.gold_churn_scores TO `retention_team`;
-- Only the job's service principal may register or promote models.
GRANT CREATE MODEL ON SCHEMA workspace.churn TO `churn-job-sp`;
