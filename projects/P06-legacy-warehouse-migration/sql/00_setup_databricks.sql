-- Run once.
CREATE SCHEMA IF NOT EXISTS workspace.sales_dw;
-- The JDBC URL holds a user and password: keep it in a secret scope (CLI):
--   databricks secrets create-scope legacy
--   databricks secrets put-secret legacy jdbc_url
--     e.g. jdbc:sqlserver://legacy-dw.internal:1433;databaseName=SalesDW;user=svc_migration;password=...;encrypt=true
-- Better still, if the legacy database is SQL Server, MySQL, PostgreSQL, Oracle, Teradata, Redshift, Snowflake or similar:
-- Lakehouse Federation lets you query it in place for the recon queries:
--   CREATE CONNECTION legacy_conn TYPE sqlserver OPTIONS (host '...', port '1433', user secret('legacy','user'), password secret('legacy','pwd'));
--   CREATE FOREIGN CATALOG legacy USING CONNECTION legacy_conn OPTIONS (database 'SalesDW');
