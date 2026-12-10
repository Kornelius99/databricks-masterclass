-- The auditor's questions, answered on Databricks from system tables (enable the `access` system schema first).
-- Locally the same questions are answered from audit_access_log by governance.monitor.

-- 1. Who read the restricted tables in the last 30 days, and how often?
SELECT user_identity.email AS user_name, request_params.full_name_arg AS table_name,
       count(*) AS reads, min(event_time) AS first_read, max(event_time) AS last_read
FROM system.access.audit
WHERE service_name = 'unityCatalog' AND action_name IN ('getTable', 'generateTemporaryTableCredential')
  AND request_params.full_name_arg IN ('workspace.claims.silver_customers', 'workspace.claims.silver_claims')
  AND event_date >= current_date() - INTERVAL 30 DAYS
GROUP BY ALL ORDER BY reads DESC;

-- 2. Reads of personal data outside business hours (07:00-20:00 UTC)
SELECT event_time, user_identity.email AS user_name, request_params.full_name_arg AS table_name, source_ip_address
FROM system.access.audit
WHERE service_name = 'unityCatalog' AND action_name = 'getTable'
  AND request_params.full_name_arg LIKE 'workspace.claims.silver_%'
  AND (hour(event_time) < 7 OR hour(event_time) >= 20)
  AND event_date >= current_date() - INTERVAL 7 DAYS
ORDER BY event_time DESC;

-- 3. Denied attempts (someone trying tables they have no grant on)
SELECT event_time, user_identity.email AS user_name, action_name, request_params.full_name_arg AS object,
       response.status_code, response.error_message
FROM system.access.audit
WHERE service_name = 'unityCatalog' AND response.status_code IN (401, 403)
  AND event_date >= current_date() - INTERVAL 7 DAYS
ORDER BY event_time DESC;

-- 4. Who changed permissions, masks or row filters? (changes outside the CI service principal are findings)
SELECT event_time, user_identity.email AS changed_by, action_name, request_params
FROM system.access.audit
WHERE service_name = 'unityCatalog'
  AND action_name IN ('updatePermissions', 'updateTables', 'createFunction', 'deleteFunction')
  AND event_date >= current_date() - INTERVAL 30 DAYS
ORDER BY event_time DESC;

-- 5. Is every column classified? (columns without a classification tag)
SELECT c.table_name, c.column_name
FROM workspace.information_schema.columns c
LEFT JOIN workspace.information_schema.column_tags t
  ON t.schema_name = c.table_schema AND t.table_name = c.table_name AND t.column_name = c.column_name AND t.tag_name = 'classification'
WHERE c.table_schema = 'claims' AND c.table_name LIKE 'silver_%' AND t.tag_name IS NULL;

-- 6. Which columns are restricted, and is each one masked?
SELECT t.table_name, t.column_name, t.tag_value AS classification, m.mask_name
FROM workspace.information_schema.column_tags t
LEFT JOIN workspace.information_schema.column_masks m
  ON m.table_schema = t.schema_name AND m.table_name = t.table_name AND m.column_name = t.column_name
WHERE t.schema_name = 'claims' AND t.tag_name = 'classification' AND t.tag_value IN ('confidential', 'restricted');

-- 7. Lineage: where does national_id flow to? (a copy in a table without a mask is a leak)
SELECT DISTINCT target_table_full_name, target_column_name, entity_type, entity_id
FROM system.access.column_lineage
WHERE source_table_full_name = 'workspace.claims.silver_customers' AND source_column_name = 'national_id';

-- 8. Retention runs (written by governance.retention)
SELECT * FROM workspace.claims.ops_retention_log ORDER BY run_at DESC LIMIT 20;
