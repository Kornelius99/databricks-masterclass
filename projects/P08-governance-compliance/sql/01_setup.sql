-- One-time setup on Databricks (run as the catalog owner). Groups come from the identity provider via SCIM.
CREATE SCHEMA IF NOT EXISTS workspace.claims COMMENT 'Insurance claims: governed by policy/policy.yml';

-- Attribute table behind the region row filter. Fed from HR / the identity provider, never edited by hand.
CREATE TABLE IF NOT EXISTS workspace.claims.user_attributes (
  user_name STRING NOT NULL, attribute STRING NOT NULL, value STRING NOT NULL, updated_at TIMESTAMP
) COMMENT 'Who has which region. Read by the row filter functions';
-- Only the platform may change it; everybody's row filter reads it, so it must not be writable by readers.
REVOKE ALL PRIVILEGES ON TABLE workspace.claims.user_attributes FROM `account users`;
GRANT SELECT ON TABLE workspace.claims.user_attributes TO `data_engineers`;

-- Example rows (the same people as policy.yml)
MERGE INTO workspace.claims.user_attributes t
USING (VALUES ('sara@insure.example', 'region', 'north'), ('li@insure.example', 'region', 'south')) s(user_name, attribute, value)
ON t.user_name = s.user_name AND t.attribute = s.attribute
WHEN MATCHED THEN UPDATE SET value = s.value, updated_at = current_timestamp()
WHEN NOT MATCHED THEN INSERT (user_name, attribute, value, updated_at) VALUES (s.user_name, s.attribute, s.value, current_timestamp());

-- Schema-level access: USE only. Table access comes from 02_policy_compiled.sql.
GRANT USE CATALOG ON CATALOG workspace TO `claims_adjusters`;
GRANT USE CATALOG ON CATALOG workspace TO `fraud_investigators`;
GRANT USE CATALOG ON CATALOG workspace TO `analysts`;
GRANT USE CATALOG ON CATALOG workspace TO `external_auditors`;
GRANT USE CATALOG ON CATALOG workspace TO `data_engineers`;
GRANT USE SCHEMA ON SCHEMA workspace.claims TO `claims_adjusters`;
GRANT USE SCHEMA ON SCHEMA workspace.claims TO `fraud_investigators`;
GRANT USE SCHEMA ON SCHEMA workspace.claims TO `analysts`;
GRANT USE SCHEMA ON SCHEMA workspace.claims TO `external_auditors`;
GRANT USE SCHEMA ON SCHEMA workspace.claims TO `data_engineers`;
