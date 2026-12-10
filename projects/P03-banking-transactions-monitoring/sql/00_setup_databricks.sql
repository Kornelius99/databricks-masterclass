-- Run once in a Databricks SQL editor or notebook (Free Edition works).
CREATE CATALOG IF NOT EXISTS workspace;
CREATE SCHEMA IF NOT EXISTS workspace.banking;
CREATE VOLUME IF NOT EXISTS workspace.banking.landing;
-- Upload the generated folders into the volume so you get:
--   /Volumes/workspace/banking/landing/accounts/accounts.csv
--   /Volumes/workspace/banking/landing/transactions/txn_YYYY-MM-DD.csv
--   /Volumes/workspace/banking/landing/core/core_balances_YYYY-MM-DD.csv

-- Customer data: only the operations group sees account ids next to balances.
-- GRANT SELECT ON SCHEMA workspace.banking TO `bank-ops`;
-- GRANT SELECT ON TABLE workspace.banking.gold_alerts TO `compliance`;
-- GRANT MODIFY ON TABLE workspace.banking.gold_alerts TO `compliance`;   -- investigators set the status
