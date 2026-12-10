# P06 · Legacy warehouse migration with a reconciliation framework

**Level:** senior · **Stack:** Spark JDBC (partitioned reads), Delta MERGE (`whenNotMatchedBySource`), watermarks, a config-driven recon framework · **Runs on:** laptop or Databricks

The company is switching off a 15-year-old on-prem SQL warehouse. Moving the data is the easy part. The hard part is the
question the CFO will ask on cutover day: **"How do you know the new numbers are right?"** This project answers it with evidence.

The legacy warehouse (a SQLite file here, standing in for SQL Server, Oracle or Teradata) has the usual habits:

| Habit | Example | Translation |
|---|---|---|
| CHAR keys padded with spaces | `'C000123   '` | `trim` |
| Dates as text, day first | `'07/03/2026'` | `to_date(..., 'dd/MM/yyyy')` |
| Money in integer cents | `1999` | `/ 100` as `decimal(12,2)` |
| Status codes | `C`, `X`, `P` | `completed`, `cancelled`, `pending` |
| Empty string means unknown | `email = ''` | `NULL` |
| NULL means zero | `discount_pct = NULL` | `0` |
| Purge jobs hard-delete rows | order 296 just disappears | soft delete, with its lines |
| A report everyone trusts | `vw_monthly_revenue` | `gold_monthly_revenue` + parity check |

## Architecture

```mermaid
flowchart LR
  L[(legacy warehouse)] -->|JDBC, 4 parallel ranges| X[extract<br>full, or last_modified > watermark]
  L -->|key-only read| DEL[find hard deletes]
  X --> T[translate<br>every legacy habit, one place]
  T --> M[MERGE into silver<br>lines: whenNotMatchedBySource]
  DEL --> M
  M --> G[gold_monthly_revenue]
  L -->|hand-written legacy SQL| R{recon framework}
  M --> R
  G --> R
  R --> RES[ops_recon_results<br>ops_recon_row_diffs]
  R -->|any fail| STOP[job fails · cutover blocked]
```

## The reconciliation framework
For each table, a **legacy-side SQL query written by hand** (if both sides shared the translation code, a bug in it would reconcile perfectly)
is compared with the migrated table:

| Check | Catches | Cost |
|---|---|---|
| `row_count`, `distinct_keys` | lost or duplicated rows | cheap |
| `sum(measure)` | unit errors, rounding, lost rows | cheap |
| `min/max(date)` | date format errors (day/month swapped) | cheap |
| `nulls(column)` | `''` vs `NULL`, failed parses | cheap |
| `row_hash` | **any** changed value, with the exact key and column | one join |
| `report_parity` | the report the business trusts gives the same numbers | one query |

Known differences are explicit, not hidden: **KD-01** allows 1 cent per line on `net_amount`, because legacy rounds in floating point
(so `x.xx5` sometimes rounds down) and the lakehouse uses decimal `HALF_UP`. A 2-cent difference still fails.

## What the framework found while building this
These were real bugs in my first version, caught by the recon before any test was written:
1. **90 order lines were 1 cent off.** That is float vs decimal rounding, now documented as KD-01 and tolerated per row.
2. **The monthly report was off by up to a few dollars per row.** Legacy adds unrounded line amounts and rounds once; I had added rounded lines. Gold now follows the legacy rule.
3. **After the purge, line totals were too high.** The soft delete didn't cascade from orders to their lines. It does now.
4. **JDBC typed `TRIM(customer_id)` as a decimal.** Drivers report computed columns badly; every recon query now declares `customSchema`.

## Run it locally
```bash
pip install -r ../../requirements.txt     # the SQLite JDBC driver is downloaded by Spark on first run
export PYTHONPATH=src
python -c "from migration.legacy import build_legacy; build_legacy('legacy.db')"
python -m migration.migrate --jdbc-url jdbc:sqlite:legacy.db      # full load
python -m migration.recon   --jdbc-url jdbc:sqlite:legacy.db      # 23 checks, fails on any difference
python -c "from migration.legacy import apply_day2_changes; print(apply_day2_changes('legacy.db'))"
python -m migration.migrate --jdbc-url jdbc:sqlite:legacy.db      # incremental
python -m migration.recon   --jdbc-url jdbc:sqlite:legacy.db
pytest
```

## Results
| Run | Extracted | Recon |
|---|---|---|
| Full load | 50 products, 500 customers, 5,000 orders (4 parallel reads), 15,024 lines (4 parallel reads) | 23/23 pass |
| Day 2 (legacy kept running) | 120 customers, **341 orders** (300 new + 40 cancelled + 1 edited), 1,019 lines | 23/23 pass |
| Rerun | 0 customers, 0 orders, 0 lines (products are a full reload by design) | 23/23 pass |

Day 2 also had **15 orders purged** in legacy: they are kept here with `is_deleted = true`, and so are their lines.
One order had a line removed; `whenNotMatchedBySource` soft-deleted that line, scoped to the orders that were re-read.

## Acceptance checks (`pytest`, 14 tests)
| Migration | Framework (it catches what it should) |
|---|---|
| `test_full_load_reconciles_on_every_check` | `test_recon_catches_a_unit_error` (one order's prices ×100) |
| `test_big_tables_are_read_in_parallel_ranges` | `test_recon_catches_missing_rows_and_names_them` |
| `test_legacy_habits_are_translated` | `test_recon_finds_one_changed_value_among_thousands` (one email) |
| `test_the_new_report_matches_the_legacy_report` | `test_tolerance_allows_one_cent_but_not_two` |
| `test_incremental_reads_only_what_changed` | `test_strict_mode_stops_the_cutover` |
| `test_hard_deletes_in_legacy_become_soft_deletes_with_their_lines` | |
| `test_a_line_removed_in_legacy_is_removed_here` | |
| `test_watermark_is_the_newest_row_read_not_the_clock` | |
| `test_a_rerun_reads_nothing` | |

## Run it on Databricks
1. Put the JDBC URL in a secret scope ([`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql)); add your database's JDBC driver to the job environment.
2. From `deploy/`: `databricks bundle deploy -t dev`. The job has two tasks: `migrate`, then `reconcile`, which fails the run on any failed check.
3. [`sql/recon_dashboard.sql`](sql/recon_dashboard.sql) is the cutover-readiness dashboard. [`docs/cutover_runbook.md`](docs/cutover_runbook.md) is the plan.

## What to say about it
See [INTERVIEW.md](INTERVIEW.md). Tables and columns: [docs/data_dictionary.md](docs/data_dictionary.md).

## Make it yours
- Point it at a real PostgreSQL or SQL Server in Docker: change `DRIVER`, the URL and the legacy SQL dialect.
- Use Lakehouse Federation for the recon queries instead of JDBC reads.
- Add a stored-procedure translation: pick one legacy procedure and rewrite it as a tested PySpark function.
- Add column-level profiling (distinct counts, top values) to compare distributions, not only totals.
