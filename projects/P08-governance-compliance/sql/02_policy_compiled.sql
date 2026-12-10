-- Generated from policy/policy.yml. Do not edit by hand.
USE CATALOG workspace;

-- silver_customers (owner: claims-data-team)
ALTER TABLE workspace.claims.silver_customers SET TAGS ('owner' = 'claims-data-team', 'retention_days' = '2555');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN customer_id SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN full_name SET TAGS ('classification' = 'confidential');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN national_id SET TAGS ('classification' = 'restricted');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN email SET TAGS ('classification' = 'confidential');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN region SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN last_claim_date SET TAGS ('classification' = 'internal');
GRANT SELECT ON TABLE workspace.claims.silver_customers TO `analysts`;
GRANT SELECT ON TABLE workspace.claims.silver_customers TO `claims_adjusters`;
GRANT SELECT ON TABLE workspace.claims.silver_customers TO `data_engineers`;
GRANT SELECT ON TABLE workspace.claims.silver_customers TO `fraud_investigators`;
CREATE OR REPLACE FUNCTION workspace.claims.mask_silver_customers_full_name(v STRING) RETURN CASE WHEN is_account_group_member('claims_adjusters') OR is_account_group_member('fraud_investigators') THEN v WHEN is_account_group_member('analysts') OR is_account_group_member('data_engineers') THEN regexp_replace(v, '([A-Za-z])[A-Za-z]*', '$1.') ELSE NULL END;
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN full_name SET MASK workspace.claims.mask_silver_customers_full_name;
CREATE OR REPLACE FUNCTION workspace.claims.mask_silver_customers_national_id(v STRING) RETURN CASE WHEN is_account_group_member('fraud_investigators') THEN v WHEN is_account_group_member('claims_adjusters') THEN concat('***-**-', right(v, 4)) ELSE NULL END;
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN national_id SET MASK workspace.claims.mask_silver_customers_national_id;
CREATE OR REPLACE FUNCTION workspace.claims.mask_silver_customers_email(v STRING) RETURN CASE WHEN is_account_group_member('claims_adjusters') OR is_account_group_member('fraud_investigators') THEN v WHEN is_account_group_member('analysts') OR is_account_group_member('data_engineers') THEN concat('***@', substring_index(v, '@', -1)) ELSE NULL END;
ALTER TABLE workspace.claims.silver_customers ALTER COLUMN email SET MASK workspace.claims.mask_silver_customers_email;
CREATE OR REPLACE FUNCTION workspace.claims.rf_silver_customers(v STRING) RETURN is_account_group_member('fraud_investigators') OR is_account_group_member('analysts') OR is_account_group_member('data_engineers') OR EXISTS (SELECT 1 FROM workspace.claims.user_attributes a WHERE a.user_name = current_user() AND a.attribute = 'region' AND a.value = v);
ALTER TABLE workspace.claims.silver_customers SET ROW FILTER workspace.claims.rf_silver_customers ON (region);

-- silver_claims (owner: claims-data-team)
ALTER TABLE workspace.claims.silver_claims SET TAGS ('owner' = 'claims-data-team', 'retention_days' = '2555');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN claim_id SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN customer_id SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN region SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN claim_type SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN amount SET TAGS ('classification' = 'confidential');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN status SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN filed_date SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN adjuster_id SET TAGS ('classification' = 'internal');
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN notes SET TAGS ('classification' = 'restricted');
GRANT SELECT ON TABLE workspace.claims.silver_claims TO `analysts`;
GRANT SELECT ON TABLE workspace.claims.silver_claims TO `claims_adjusters`;
GRANT SELECT ON TABLE workspace.claims.silver_claims TO `data_engineers`;
GRANT SELECT ON TABLE workspace.claims.silver_claims TO `fraud_investigators`;
CREATE OR REPLACE FUNCTION workspace.claims.mask_silver_claims_amount(v DECIMAL(12,2)) RETURN CASE WHEN is_account_group_member('claims_adjusters') OR is_account_group_member('fraud_investigators') THEN v WHEN is_account_group_member('analysts') OR is_account_group_member('data_engineers') THEN cast(round(v, -3) as decimal(12,2)) ELSE NULL END;
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN amount SET MASK workspace.claims.mask_silver_claims_amount;
CREATE OR REPLACE FUNCTION workspace.claims.mask_silver_claims_notes(v STRING) RETURN CASE WHEN is_account_group_member('fraud_investigators') THEN v WHEN is_account_group_member('claims_adjusters') THEN '[REDACTED]' ELSE NULL END;
ALTER TABLE workspace.claims.silver_claims ALTER COLUMN notes SET MASK workspace.claims.mask_silver_claims_notes;
CREATE OR REPLACE FUNCTION workspace.claims.rf_silver_claims(v STRING) RETURN is_account_group_member('fraud_investigators') OR is_account_group_member('analysts') OR is_account_group_member('data_engineers') OR EXISTS (SELECT 1 FROM workspace.claims.user_attributes a WHERE a.user_name = current_user() AND a.attribute = 'region' AND a.value = v);
ALTER TABLE workspace.claims.silver_claims SET ROW FILTER workspace.claims.rf_silver_claims ON (region);

-- gold_claims_monthly (owner: claims-data-team)
ALTER TABLE workspace.claims.gold_claims_monthly SET TAGS ('owner' = 'claims-data-team', 'retention_days' = '3650');
ALTER TABLE workspace.claims.gold_claims_monthly ALTER COLUMN month_start SET TAGS ('classification' = 'public');
ALTER TABLE workspace.claims.gold_claims_monthly ALTER COLUMN region SET TAGS ('classification' = 'public');
ALTER TABLE workspace.claims.gold_claims_monthly ALTER COLUMN claim_type SET TAGS ('classification' = 'public');
ALTER TABLE workspace.claims.gold_claims_monthly ALTER COLUMN claims SET TAGS ('classification' = 'public');
ALTER TABLE workspace.claims.gold_claims_monthly ALTER COLUMN total_amount SET TAGS ('classification' = 'public');
GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `analysts`;
GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `claims_adjusters`;
GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `data_engineers`;
GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `external_auditors`;
GRANT SELECT ON TABLE workspace.claims.gold_claims_monthly TO `fraud_investigators`;
