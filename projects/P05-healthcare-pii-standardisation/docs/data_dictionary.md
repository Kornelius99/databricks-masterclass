# Data dictionary: P05 healthcare

Sensitivity: **R** = restricted (personal data), **P** = pseudonymous (patient_key only), **A** = aggregate / safe to share.

| Table | Sens. | Grain | Key columns |
|---|---|---|---|
| bronze_patients | R | one row per source patient record | site, source_patient_id, raw (original row as JSON) |
| bronze_encounters | R | one row per source encounter row | site, source_patient_id, raw |
| ref_department_mapping | A | site + source code | site, source_code, department |
| silver_patient_xref | P | site + source_patient_id | patient_key, match_method (`national_id`, `name_dob`, `unmatched`) |
| silver_patients_pii | R | one row per patient | patient_key, first_name, last_name, dob, gender (M/F), phone (E.164), email (lower case), national_id (digits), postcode, sites |
| silver_quarantine | A | one row per rejected encounter | site, encounter_id, source_dept, source_dx, reject_reason |
| silver_encounters | P | one row per encounter | encounter_key (sha2 of site:id), site, encounter_id, patient_key, department, diagnosis (ICD-10 `X99.9`), admit_ts, discharge_ts, los_days, cost |
| gold_encounters_flagged | P | one row per encounter | + prev_discharge_ts, prev_site, days_since_discharge, is_readmission (≤ 30 days), cross_site |
| gold_department_monthly | A* | month + department | encounters, patients, avg_los_days, readmissions, readmission_rate, total_cost |
| gold_department_monthly_public | A | month + department | same measures, NULL when encounters < 5, `suppressed` flag |
| gold_patient_profile | P | one row per patient | patient_key, birth_year, age_band, gender, postcode_area (first 3 chars), n_sites, encounters |
| ops_erasure_log | P | one row per erasure | patient_key, erased_at, rows_deleted |

\* internal: small cells are visible, so it is granted to analysts only.

## Reject reasons (encounters)
`unknown_patient`, `bad_timestamp`, `discharge_before_admit`, `unmapped_department`, `invalid_diagnosis`, `cost_not_numeric`. The first that applies wins.

## Standardisation rules
| Field | Rule |
|---|---|
| Name | split "LAST, First" at the comma; `initcap` |
| Date of birth | site A `yyyy-MM-dd`, site B `dd/MM/yyyy` |
| Gender | M/F/male/female/1/2 → `M` or `F` |
| Phone | digits only, leading 0 replaced by +971 → `+9715XXXXXXXX` |
| National id | digits only; blank → NULL |
| Diagnosis | upper case, dot removed, then re-inserted after 3 characters; must match `^[A-Z][0-9]{2}(\.[0-9A-Z]{1,4})?$` |
| Department | via `ref_department_mapping`; unknown codes are quarantined, never guessed |
