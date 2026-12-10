# P03 · Banking transactions: balances, alerts and reconciliation

**Level:** intermediate · **Stack:** PySpark, Delta Lake MERGE, window functions, Databricks Jobs · **Runs on:** laptop or Databricks Free Edition

A bank's payments hub sends a file of transactions every day. Operations needs a correct closing balance for every account, every day.
Compliance needs alerts on suspicious patterns. And every balance has to agree with the core banking system, or someone has to explain why.

The real feed is messy:

- some rows are **broken**: an amount of `N/A`, an account that doesn't exist, a direction of `X`, a currency the bank doesn't book;
- some transactions are **sent twice**, in the same file or in the next day's file;
- some transactions **arrive a day or two late**, so yesterday's balance was wrong when it was first calculated;
- once in a while a transaction is **lost** and never arrives at all.

This project handles all four, raises four kinds of alerts, and proves every number with 12 tests.

## Architecture

```mermaid
flowchart LR
  T[txn_YYYY-MM-DD.csv<br>payments hub] --> B[bronze_transactions<br>strings + source file]
  B --> Q[silver_quarantine<br>row + reason]
  B --> S[silver_transactions<br>MERGE insert-only on txn_id]
  A[accounts.csv<br>opening balance] --> G
  S --> G[gold_daily_balances<br>rewritten from the earliest changed day]
  S --> AL[gold_alerts<br>4 rules, stable alert_id]
  C[core_balances_YYYY-MM-DD.csv<br>core banking] --> R[gold_recon<br>lake vs core, per account per day]
  G --> R
  L[ops_ingested_files / ops_runs] -.- B
```

## How it works
| Step | What it does | Why |
|---|---|---|
| Incremental ingest | Loads only files not in `ops_ingested_files`; bronze is replaced by source file | A crashed or repeated run can never double-load |
| Validation | `try_cast` every column, first failing check gives the reason | Bad rows are kept and explained, never silently dropped |
| `silver_transactions` | `MERGE` on `txn_id`, insert only | A transaction re-sent next week is still counted once |
| Late data | Each row keeps `txn_date` (when it happened) and `late_days` (how late it came) | The balance goes on the right day, and you can measure the feed |
| Daily balances | Opening balance + running sum; only days from the earliest changed date are rewritten (`replaceWhere`) | Late data fixes the past without rebuilding all history |
| Alerts | Four rules with thresholds in one config; `alert_id = sha2(rule, account, txn)`; insert-only MERGE | Reruns never duplicate an alert, and an investigator's decision is never overwritten |
| Reconciliation | Every account, every day: lake balance vs core balance | A **timing break** clears when the late file lands; a **real break** stays and points to the day it started |
| Integrity checks | No duplicate txn_id; one balance per account per day; sum of transactions = sum of daily movements | The run fails (`ReconciliationError`) before anyone reads a wrong number |

### The four alert rules
| Rule | Fires when | Real-world name |
|---|---|---|
| `LARGE_CASH` | a cash transaction is 10,000 or more | Currency transaction report |
| `STRUCTURING` | 3 or more cash deposits between 9,000 and 9,999.99 inside any 24 hours | Smurfing: staying under the reporting limit |
| `DORMANT_REACTIVATION` | a debit of 2,000+ after 180+ days of no activity | Account takeover |
| `RAPID_PASS_THROUGH` | a credit of 5,000+ and a debit of 90%+ of it within 2 hours | Mule account |

`STRUCTURING` uses a **range window on seconds**, not a group-by on the date, so three deposits at 22:00, 02:30 and 07:45 are caught even though they cross midnight.

## Run it locally
```bash
pip install -r ../../requirements.txt -r requirements.txt
export PYTHONPATH=src
python -m banking.generate --landing landing --days 10
python -m banking.pipeline --landing landing --root lakehouse --through 2026-11-04   # first 3 days
python -m banking.pipeline --landing landing --root lakehouse                       # catch up
pytest
```

## Results (10 days, 40 accounts, seed 7)
Replayed in three runs, the way a real job meets the data:
```
run 1  3 files  bronze 611   quarantined 11  inserted 595   duplicates 5   late 1  alerts 1  matched 114  breaks 6
run 2  2 files  bronze 418   quarantined 11  inserted 407   duplicates 0   late 6  alerts 2  matched 196  breaks 4   rewrite_from 2026-11-04
run 3  5 files  bronze 1046  quarantined 23  inserted 1010  duplicates 13  late 7  alerts 4  matched 394  breaks 6   rewrite_from 2026-11-06
run 4  0 files  (rerun: nothing loaded, nothing changed)
```
- **2,075 rows** in, **45 quarantined** (14 amount not numeric, 12 bad direction, 12 unsupported currency, 7 unknown account), **18 duplicates** ignored, **2,012 transactions** booked.
- **14 late transactions** were booked on the day they happened. Run 2 rewrote balances from 4 November, not from the start.
- After run 1 there were **6 breaks**: every one was a timing break, caused by transactions that had not arrived yet. All of them cleared.
- At the end, **394 of 400** account-days match the core system. The 6 left are **one account from 6 November onward, off by exactly 640.00**:
  a card payment the core booked and the feed never sent. The report shows the day it started, which is where an analyst starts looking.
- **7 alerts**, exactly the planted ones: 2 large cash, 3 structuring (one pattern crosses midnight), 1 dormant account, 1 pass-through.

## Acceptance checks (`pytest`, 12 tests)
| Check | Test |
|---|---|
| bronze = quarantined + inserted + duplicates | `test_every_row_is_accounted_for` |
| each bad row gets the right reason | `test_bad_rows_are_quarantined_with_the_right_reason` |
| a re-sent transaction is counted once | `test_resent_transactions_are_counted_once` |
| a late transaction lands on the day it happened | `test_late_transactions_are_booked_on_the_day_they_happened` |
| timing breaks clear when the late file arrives | `test_timing_breaks_clear_when_the_late_file_arrives` |
| a lost transaction shows as a real break, from the right day, for the right amount | `test_a_lost_transaction_is_found_as_a_real_break` |
| alerts equal the planted cases, no more, no fewer | `test_alerts_match_the_planted_cases_exactly` |
| structuring across midnight is caught | `test_structuring_is_caught_across_midnight` |
| closing balance = opening + movements | `test_balances_equal_opening_plus_movements` |
| a rerun loads nothing and changes nothing | `test_rerun_loads_nothing_and_changes_nothing` |
| an investigator's status survives a rerun | `test_an_investigators_decision_survives_a_rerun` |
| a threshold change needs no code change | `test_changing_a_threshold_needs_no_code_change` |

## Run it on Databricks
1. Run [`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql) and upload `landing/` to the volume.
2. From `deploy/`: `databricks bundle deploy -t dev`, then `databricks bundle run banking_daily -t dev`.
3. Open [`sql/reports.sql`](sql/reports.sql) for the morning check, open breaks and the alert queue. [`sql/checks.sql`](sql/checks.sql) must return zero rows.

The same code runs in both places: `Lake(root=...)` writes Delta folders on your laptop, `Lake(catalog="workspace.banking")` writes Unity Catalog tables.

## What to say about it
See [INTERVIEW.md](INTERVIEW.md) for the two-minute story, CV bullets and the questions you'll be asked.
Table and column details are in [docs/data_dictionary.md](docs/data_dictionary.md).

## Make it yours (next steps)
- Move the thresholds from `RULES` into a Delta table owned by compliance, like the rules table in P02.
- Add a `gold_alert_cases` table that groups alerts per customer, so one investigator sees the whole picture.
- Stream the payments feed with Auto Loader (see P04) and keep balances as a `foreachBatch` upsert.
- Add multi-currency: an FX rates table, and book in account currency.
