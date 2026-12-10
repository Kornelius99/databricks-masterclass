# P03 interview kit: banking transactions

## The two-minute story
> "I built the daily transaction pipeline for a retail bank on Databricks. A payments hub sends a file every day, and the feed has
> broken rows, duplicates, transactions that arrive a day or two late, and the odd transaction that never arrives.
> I land everything in bronze as strings, validate in silver with a reason for every rejected row, and MERGE on the transaction id,
> insert-only, so a re-sent transaction can't be counted twice. Daily balances are opening balance plus a running sum, and when late
> data arrives I only rewrite balances from the earliest day that changed. Every day I reconcile every account against the core
> banking balance. Timing breaks clear when the late file lands; a real break stays, and the report shows the day it started.
> On top of that, four compliance rules raise alerts with a stable id, so reruns never duplicate them and an investigator's decision is never overwritten."

## CV bullets
- Built a daily transaction pipeline on Databricks (PySpark, Delta MERGE) for 40 accounts and about 2,000 transactions per 10 days, with validation, quarantine and insert-only deduplication.
- Handled late-arriving data by booking on transaction date and rewriting balances only from the earliest changed day (`replaceWhere`), instead of rebuilding history.
- Reconciled every account-day against the core banking system, separating timing breaks from real breaks; found a lost 640.00 payment on the day it started.
- Implemented four AML-style rules (large cash, structuring with a 24-hour range window, dormant reactivation, pass-through) with idempotent alert ids; 12 acceptance tests.

## Questions you'll get

**How do you handle late-arriving data?**
I keep two dates: when the transaction happened (`txn_date`) and when it arrived (`_file_date`). Balances use `txn_date`.
When a run inserts rows, I take the minimum `txn_date` of the new rows and rewrite balances from that day forward with `replaceWhere`.
Older days are untouched. I also store `late_days`, so I can tell the payments team their feed is late, with numbers.

**How do you make sure a transaction is never counted twice?**
`MERGE` on `txn_id` with only `whenNotMatchedInsertAll`. Within one batch I first keep one row per id with `row_number`, because MERGE
fails if two source rows match the same target row. Across batches, the MERGE ignores anything already there. A test re-sends 18 rows and checks the count.

**What's the difference between a timing break and a real break?**
A timing break is the core system booking a transaction we haven't received yet. It clears on its own when the late file arrives.
A real break never clears. I recompute the reconciliation every run, so a timing break disappears, and a real break stays and shows its
first date. In my data, one account was off by exactly 640.00 from 6 November onward: a card payment the core had and the feed didn't.

**Why a range window for structuring instead of grouping by day?**
Grouping by date misses deposits that cross midnight, and people who structure know that. I convert the timestamp to seconds and use
`rangeBetween(-86399, 0)`, a true rolling 24 hours. Three deposits at 22:00, 02:30 and 07:45 raise an alert; a daily group-by wouldn't.

**A rerun created duplicate alerts and overwrote what investigators had closed. How do you prevent that?**
The alert id is a hash of rule, account and transaction, so the same finding always gets the same id. Alerts are inserted with an
insert-only MERGE, and the status column belongs to the investigators. A test closes an alert, reruns detection, and checks it stays closed.

**Why decimal and not double for money?**
Doubles can't represent 0.10 exactly, so sums drift by fractions of a cent, and then a reconciliation that should match doesn't.
`decimal(18,2)` sums exactly, so "difference = 0.00" really means zero.

**What makes the job fail, and what doesn't?**
Business findings don't fail it: breaks and alerts are outputs for people to work on. Broken invariants do: a duplicate id in silver,
a missing account-day, or the sum of transactions not equal to the sum of daily movements. Those raise `ReconciliationError`, the job
fails, and the on-failure email goes out before anyone uses a balance.

**How would this scale to 10 million accounts?**
Partition or liquid-cluster `silver_transactions` and `gold_daily_balances` by date; the `replaceWhere` rewrite then touches only recent
partitions. Compute the running balance from the last good closing balance instead of from the opening balance, so each run only reads
the changed days. The alert rules are per account, so they parallelise naturally; the pass-through self-join should be limited to the
last few days of data.

## Whiteboard sketch
```
files -> bronze (strings) -> validate -> quarantine (reason)
                                     \-> MERGE insert-only on txn_id -> silver
silver + opening -> running sum -> balances (rewrite from min changed date)
balances vs core -> recon (matched / break, first break date)
silver -> 4 rules -> alerts (stable id, insert-only, status owned by people)
```
