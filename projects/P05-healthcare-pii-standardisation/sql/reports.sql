-- 1. Department scorecard (de-identified)
SELECT month, department, encounters, avg_los_days, readmissions, readmission_rate, total_cost
FROM workspace.health.gold_department_monthly ORDER BY month, department;

-- 2. Readmissions that only exist because the two hospitals were matched
SELECT department, count(*) AS cross_site_readmissions
FROM workspace.health.gold_encounters_flagged WHERE cross_site GROUP BY department;

-- 3. How patients were matched (watch the unmatched share)
SELECT site, match_method, count(*) AS records FROM workspace.health.silver_patient_xref GROUP BY ALL ORDER BY 1, 2;

-- 4. Data quality per hospital
SELECT site, reject_reason, count(*) AS encounters FROM workspace.health.silver_quarantine GROUP BY ALL ORDER BY 1, 3 DESC;

-- 5. Patient mix by age band (safe to share)
SELECT age_band, gender, count(*) AS patients, sum(encounters) AS encounters
FROM workspace.health.gold_patient_profile GROUP BY ALL ORDER BY 1, 2;

-- 6. Erasure audit
SELECT * FROM workspace.health.ops_erasure_log ORDER BY erased_at DESC;
