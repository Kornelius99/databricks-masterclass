# P05 · Healthcare: two hospitals, one standard, no personal data in analytics

**Level:** intermediate to senior · **Stack:** PySpark, Delta Lake, Unity Catalog masks and row filters, secret scopes · **Runs on:** laptop or Databricks Free Edition

A healthcare group has just bought a second hospital. Management wants one set of numbers: length of stay, cost and 30-day
readmissions per department. The two hospitals agree on nothing:

| | Site A | Site B |
|---|---|---|
| Patient id | `mrn` A100060 | `patient_no` B-70060 |
| Name | `first_name`, `last_name` | `full_name` = "QASIM, Hana" |
| Date of birth | 1981-03-07 | 07/03/1981 |
| Gender | M / F | male / female / 1 / 2 |
| Phone | 050 123 4567 | +971-50-123-4567 |
| National id | 784198112345678 | 784-1981-1234567-8, or **blank** |
| Department | CARD, ORTH, EMER, PEDS, ONC | 101, 205, 300, 410, 520 |
| Diagnosis | I21.9 | I21.9 or `i219` |

And the data is personal health data. Analysts must never see a name, phone or national id, the key that links a patient
across tables must not be reversible, small groups must not be published, and a patient can ask to be **erased everywhere**.

## Architecture

```mermaid
flowchart LR
  A[Site A extracts] --> B[bronze_patients / bronze_encounters<br>raw JSON per row · RESTRICTED]
  BB[Site B extracts] --> B
  B --> S[standardise<br>dates, gender, phone E.164, ICD-10, department map]
  S --> M[match patients<br>1 national id · 2 name + DOB, only if unique]
  M --> X[silver_patient_xref]
  M --> P[silver_patients_pii<br>golden record · RESTRICTED + column masks]
  S --> E[silver_encounters<br>patient_key only]
  S -.-> Q[silver_quarantine]
  E --> G[gold_encounters_flagged<br>30-day readmission, cross-site]
  G --> D[gold_department_monthly]
  D --> PUB[gold_department_monthly_public<br>counts under 5 suppressed]
  P --> PR[gold_patient_profile<br>birth year, age band, postcode area]
```

## The privacy design
| Risk | Control | Where |
|---|---|---|
| A key that can be rebuilt from a known national id | `patient_key = sha2(pepper ‖ national id)`; the pepper is a secret, read from a secret scope; **no secret, no run** | `pepper()`, `match_patients` |
| Analysts see personal data | Gold has no name, phone, email, national id or full date of birth; a test scans every value | `build_gold`, `test_gold_tables_contain_no_personal_data` |
| People in restricted tables see more than they need | Unity Catalog column masks (phone, email, national id) and a row filter per hospital | `sql/01_access_control.sql` |
| Small groups identify people | Published table hides every cell with fewer than 5 encounters | `gold_department_monthly_public` |
| Right to erasure | Delete by key in every table **including bronze**, rebuild gold, then `VACUUM` so time travel can't bring it back | `erase_patient` |
| Wrong merge of two people | Name + date of birth links only to exactly one candidate; look-alikes stay apart | `match_patients` |

## Run it locally
```bash
pip install -r ../../requirements.txt
export PYTHONPATH=src
export PII_PEPPER="$(python -c 'import secrets; print(secrets.token_hex(32))')"   # keep the same value between runs
python -m health.generate --landing landing
python -m health.pipeline --landing landing --root lakehouse
pytest
```

## Results (seed 9)
```
147 patient records (80 site A + 67 site B) -> 122 patients
  140 matched by national id · 5 by name + date of birth · 2 look-alikes kept separate
268 encounter rows -> 251 used · 4 duplicates · 13 quarantined
  4 unmapped department (ward X77) · 3 invalid diagnosis · 3 discharge before admission · 3 unknown patient
6 readmissions within 30 days · 3 of them at the other hospital
```
- Before matching, a patient discharged from site A and admitted to site B 12 days later is **two different people** and the
  readmission is invisible. After matching it is counted. Half of all readmissions in this data are like that.
- February Emergency shows **5 readmissions out of 16 encounters (31%)**: the number management is actually asking about.
- **5 department-months** have fewer than 5 encounters and are suppressed in the public table.
- Erasing one patient who is at both hospitals removes 1 golden record, **2 bronze rows** (one per hospital), their encounters, and
  their row in every gold table. After `VACUUM`, reading the old version fails: the files are gone.

## Acceptance checks (`pytest`, 10 tests)
| Check | Test |
|---|---|
| no secret, no run | `test_no_secret_no_run` |
| the same person at two hospitals becomes one patient | `test_the_same_person_at_two_hospitals_becomes_one_patient` |
| look-alikes are not merged | `test_look_alikes_are_not_merged` |
| the key can't be rebuilt without the secret | `test_patient_key_cannot_be_rebuilt_without_the_secret` |
| both sites end up in one standard | `test_both_sites_end_up_in_one_standard` |
| bad encounters are quarantined with a reason; every row accounted for | `test_bad_encounters_are_quarantined_with_a_reason` |
| readmissions include the other hospital | `test_readmissions_include_the_ones_at_the_other_hospital` |
| gold contains no personal data (every value scanned) | `test_gold_tables_contain_no_personal_data` |
| small counts are suppressed before publishing | `test_small_counts_are_suppressed_before_publishing` |
| right to erasure removes a patient everywhere, even from history | `test_zz_right_to_erasure_removes_a_patient_everywhere` |

## Run it on Databricks
1. Create the secret scope and pepper (commands at the top of [`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql)), run that file, and upload `landing/`.
2. From `deploy/`: `databricks bundle deploy -t dev`, then `databricks bundle run health_nightly -t dev`. On Databricks the job reads the pepper with `dbutils.secrets.get`.
3. Run [`sql/01_access_control.sql`](sql/01_access_control.sql): grants, column masks, a row filter per hospital, and PII tags.
4. [`sql/reports.sql`](sql/reports.sql) for the scorecard; [`sql/checks.sql`](sql/checks.sql) must return zero rows.

## What to say about it
See [INTERVIEW.md](INTERVIEW.md). Tables and columns: [docs/data_dictionary.md](docs/data_dictionary.md).

## Make it yours
- Add probabilistic matching (similar names, swapped day and month) as a **review queue**, never as an automatic merge.
- Map diagnoses to a full ICD-10 reference table and add a `diagnosis_group`.
- Replace the pepper hash with tokenisation in a separate vault table, so a key can be re-identified by a controlled process.
- Turn on Delta deletion vectors and compare the cost of an erasure.
