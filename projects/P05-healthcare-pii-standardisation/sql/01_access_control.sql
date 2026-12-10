-- Unity Catalog: who can see what. Run after the first pipeline run (the tables must exist).
-- Groups (create in the account console): phi-readers, analysts, site-a-staff, site-b-staff

-- 1. Raw and identifiable tables: only the pipeline and phi-readers
REVOKE ALL PRIVILEGES ON TABLE workspace.health.bronze_patients     FROM `account users`;
REVOKE ALL PRIVILEGES ON TABLE workspace.health.bronze_encounters   FROM `account users`;
GRANT SELECT ON TABLE workspace.health.silver_patients_pii TO `phi-readers`;

-- 2. Column masks: even phi-readers see a masked phone unless they are in the clinical group
CREATE OR REPLACE FUNCTION workspace.health.mask_phone(phone STRING)
  RETURN CASE WHEN is_account_group_member('clinical') THEN phone ELSE concat('*******', right(phone, 4)) END;
CREATE OR REPLACE FUNCTION workspace.health.mask_email(email STRING)
  RETURN CASE WHEN is_account_group_member('clinical') THEN email ELSE regexp_replace(email, '^[^@]+', '***') END;
CREATE OR REPLACE FUNCTION workspace.health.mask_national_id(nid STRING)
  RETURN CASE WHEN is_account_group_member('clinical') THEN nid ELSE NULL END;
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN phone       SET MASK workspace.health.mask_phone;
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN email       SET MASK workspace.health.mask_email;
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN national_id SET MASK workspace.health.mask_national_id;

-- 3. Row filter: each hospital's staff see only their own encounters; analysts and admins see all
CREATE OR REPLACE FUNCTION workspace.health.site_filter(site STRING)
  RETURN is_account_group_member('analysts') OR is_account_group_member('admins')
      OR (site = 'A' AND is_account_group_member('site-a-staff'))
      OR (site = 'B' AND is_account_group_member('site-b-staff'));
ALTER TABLE workspace.health.silver_encounters SET ROW FILTER workspace.health.site_filter ON (site);

-- 4. Analysts get the de-identified layer; the public table is the only one that leaves the platform
GRANT SELECT ON TABLE workspace.health.gold_encounters_flagged          TO `analysts`;
GRANT SELECT ON TABLE workspace.health.gold_department_monthly          TO `analysts`;
GRANT SELECT ON TABLE workspace.health.gold_patient_profile             TO `analysts`;
GRANT SELECT ON TABLE workspace.health.gold_department_monthly_public   TO `account users`;

-- 5. Tag the PII columns so they show up in Catalog Explorer and in audits
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN national_id SET TAGS ('pii' = 'national_id');
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN email       SET TAGS ('pii' = 'email');
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN phone       SET TAGS ('pii' = 'phone');
ALTER TABLE workspace.health.silver_patients_pii ALTER COLUMN dob         SET TAGS ('pii' = 'date_of_birth');
