-- Each query must return ZERO rows.
-- 1. One golden record per patient key
SELECT patient_key FROM workspace.health.silver_patients_pii GROUP BY 1 HAVING count(*) > 1;
-- 2. Every source record has exactly one patient key
SELECT site, source_patient_id FROM workspace.health.silver_patient_xref GROUP BY ALL HAVING count(DISTINCT patient_key) <> 1;
-- 3. Standard codes only
SELECT * FROM workspace.health.silver_encounters WHERE NOT diagnosis RLIKE '^[A-Z][0-9]{2}(\\.[0-9A-Z]{1,4})?$';
-- 4. No email or national id pattern anywhere in the de-identified layer
SELECT * FROM workspace.health.gold_patient_profile
WHERE to_json(struct(*)) RLIKE '@|784[0-9]{12}';
-- 5. Nothing published with fewer than 5 encounters
SELECT * FROM workspace.health.gold_department_monthly_public WHERE NOT suppressed AND encounters < 5;
