# P08 · Governance and compliance: one policy file, enforced and audited

**Level:** senior / lead · **Stack:** Unity Catalog (grants, tags, column masks, row filters), system tables (`system.access.audit`, lineage), Delta (DELETE + VACUUM), PySpark, YAML policy as code · **Runs on:** laptop (local enforcement + audit) and Databricks (compiled UC SQL)

An insurer keeps 3,000 claims and 400 customers. Five groups need the data, and each may see something different:

| Group | Sees |
|---|---|
| Claims adjusters | **only their own region**; names and emails in clear, national ID as `***-**-4164`, notes `[REDACTED]` |
| Fraud investigators | everything, all regions |
| Analysts | all regions, but **no personal data**: initials, `***@domain`, amounts rounded to 1,000, no ID, no notes |
| External auditors | **aggregates only** (gold) |
| Data engineers | like analysts |

The regulator asks four questions. This project answers each one with code and a test:

| Question | Answer |
|---|---|
| Who can see personal data, and why? | `policy/policy.yml`: one reviewed file. It compiles to Unity Catalog SQL (`sql/02_policy_compiled.sql`) and to the local `SecureReader`, so both mean the same thing |
| Who actually looked at it? | Every read is logged (`audit_access_log` locally, `system.access.audit` on Databricks); `monitor.anomalies` flags night-time reads, denials and volume spikes |
| Is personal data anywhere it shouldn't be? | `scanner.scan` samples every column for emails, national IDs and phone numbers and flags PII in public/internal or unclassified columns |
| Do you delete data when you have to? | `retention.enforce`: DELETE past the retention date, then VACUUM, logged in `ops_retention_log` |

## Architecture

```mermaid
flowchart LR
  P[policy/policy.yml<br>groups · classes · masks · tables · retention] --> V[policy.validate]
  V --> C[policy.compile_sql] --> UC[(Unity Catalog<br>tags · grants · masks · row filters)]
  V --> R[access.SecureReader<br>same mask SQL, locally]
  R --> L[(audit_access_log)]
  UC --> SA[(system.access.audit)]
  L --> M[monitor.anomalies<br>monitor.access_review]
  SA --> Q[sql/03_audit_queries.sql]
  S[scanner.scan] -->|PII in wrong class| F[fail the job]
  T[retention.enforce] --> D[DELETE + VACUUM] --> RL[(ops_retention_log)]
```

## Results (real run, `pytest` = 19 passed in ~55 s)

| Who | Table | Rows | What they see |
|---|---|---|---|
| sara (north adjuster) | silver_claims | **637** (north only) | amounts clear, notes `[REDACTED]` |
| li (south adjuster) | silver_claims | **774** (south only) | same |
| omar (analyst) | silver_customers | 400 | `Y. A.` · ID `NULL` · `***@mail.example` |
| dana (fraud) | silver_claims | 3,000 | everything |
| audit@firm | gold_claims_monthly | 1,418 | aggregates |
| audit@firm | silver_claims | **denied** | – |
| guest (no groups) | anything | **denied** | – |

- Compiled SQL: **51 statements**: 3 table tags, 20 column tags, 13 grants, 5 mask functions, 2 row filters. No `ALL PRIVILEGES`. Masks only where a grantee must see less.
- Scanner on the first version of the policy (`notes` classed *internal*): **38 emails and 46 national IDs** found in free text → recommends *restricted*. On the current policy: **0 findings**.
- Anomalies on 30 days of access history: the analyst's **40 night-time exports on 28 Nov** are flagged as both `off_hours_access` and `volume_spike`; the guest's denied attempt as `access_denied`; normal adjuster work raises nothing.
- Access review: `data_engineers` never read `silver_customers` in 90 days → **revoke**; adjusters and auditors → keep.
- Retention on 2026-12-10: **651 claims** and **3 customers** older than 7 years deleted and vacuumed; gold untouched (10-year rule).

## Planted problems and the test that catches each

| Planted | Caught by |
|---|---|
| Emails and IDs pasted into the `notes` free-text field | `test_scanner_finds_personal_data_in_free_text` |
| A column added without a classification | `test_scanner_finds_unclassified_columns` |
| An adjuster created without a region attribute (would see 0 or all rows) | `test_no_region_attribute_means_no_rows_not_all_rows`: denied, never "all" |
| Analyst bulk-exporting customers at 02:00 | `test_anomalies_off_hours_spike_and_denials` |
| A grant nobody uses | `test_access_review_recommends_revoking_unused_grants` |
| Unknown group, missing class, missing mask, no retention, no owner | `test_a_broken_policy_is_rejected` (5 cases) |
| Someone hand-edits the grants SQL | `test_committed_sql_matches_the_policy` |
| Claims older than 7 years still stored | `test_zz_retention_deletes_only_what_has_expired` |

## Run it

```bash
pip install pyspark==4.1.* delta-spark==4.* pyyaml
cd projects/P08-governance-compliance && python -m pytest
```

Regenerate the Unity Catalog SQL after changing the policy:

```bash
PYTHONPATH=src python -m governance.pipeline --compile-sql sql/02_policy_compiled.sql
```

On Databricks: run `sql/01_setup.sql` once, then `databricks bundle deploy -t dev` and run `claims-governance`: pipeline → apply_policy → scan_for_pii (fails the run on findings) → retention. Prod runs as a service principal, the only identity allowed to change grants; `sql/03_audit_queries.sql` checks that.

## Design decisions

- **Policy as code, compiled.** Nobody writes `GRANT` by hand. A pull request changes `policy.yml`; reviewers see the diff of `02_policy_compiled.sql`; a test fails if they drift.
- **Classification, not per-column rules.** Five groups × four classes is reviewable; 20 columns × 5 groups of hand-written rules is not.
- **Fail closed.** A user with no groups is denied. An adjuster with no region is denied, not shown everything. A column nobody is cleared for is `NULL`.
- **Row filter from an attribute table**, not one function per region: adding a region is a row, not a deployment.
- **Free text is restricted by default.** People paste anything into notes; the scanner proves it.
- **Retention deletes *and* vacuums.** DELETE alone leaves the data in old files and time travel.

## Files

`policy/policy.yml` · `src/governance/{policy,access,scanner,monitor,retention,pipeline,generate,lake}.py` · `sql/01_setup.sql`, `02_policy_compiled.sql`, `03_audit_queries.sql` · `deploy/` bundle · `docs/data_dictionary.md` · `INTERVIEW.md`
