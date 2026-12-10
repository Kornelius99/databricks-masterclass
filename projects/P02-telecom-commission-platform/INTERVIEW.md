# How to talk about P02 in an interview

## The 2-minute version
> "I built the commission platform for a telecom sales team. Orders arrive weekly and change status, from pending to completed and
> sometimes to cancelled after they were paid. Agents also move between teams, and commission depends on the team on the day of the sale.
> I load only new files, tracked in an ingest log, so reruns are safe. Orders are merged into silver so the latest version always wins.
> Agents are an SCD Type 2 dimension with valid-from and valid-to dates, and the commission fact joins each order to the agent version
> that was valid on the order date. Rates live in a rules table with product, team, dates and a priority, so a Black Friday campaign
> is a new row, not a code release. Orders I can't pay, like unknown agents or two rules tying, go to an unassigned table with a reason,
> and every run checks that completed sales equal paid plus unassigned and that no order is paid twice."

## CV bullets
- Built a commission platform on Databricks (PySpark, Delta MERGE) for 23 agents and about 2,800 orders a month, replacing hard-coded rates with a priority-based rules table.
- Implemented SCD Type 2 agent history so commission uses the team at the time of sale; mid-month team moves are split correctly on statements.
- Added incremental file ingestion, latest-version deduplication, clawback handling and automated reconciliation (sales = paid + unassigned), with 10 acceptance tests.

## Questions you'll get

**Explain SCD Type 2 and how you implemented it.**
Each change to a tracked attribute creates a new row. The old row gets `valid_to` set and `is_current = false`, and the new row starts at the snapshot date.
I detect changes with a hash of the tracked columns, then do it in one MERGE: changed rows are staged twice, once with the agent id as the merge key
(to close the old row) and once with a null key (so they're inserted as new rows).

**Why is `valid_to` exclusive?**
So the as-of join is `order_date >= valid_from AND order_date < valid_to`, with no gaps or overlaps on the change day.

**How do you make sure an order isn't paid twice?**
Three layers. Duplicates inside a batch are removed with `row_number()` by latest `updated_at`. Silver is a MERGE on `order_id`, so re-sent orders update rather than insert. The commission fact is checked for a unique `order_id` on every run, and the job fails if not.

**What happens when an order is cancelled after it's paid?**
The new status arrives with a later `updated_at`, the MERGE updates silver to cancelled, and the order drops out of the fact on the next run. In a real payroll process
you'd also report it as a clawback against the next statement. That's in the "make it yours" list.

**How does the rules engine pick a rule?**
Join every completed order to every rule that matches product, team (or `*`) and date, then keep the highest priority. If two rules tie at the top, the order goes to unassigned as `ambiguous_rule`: guessing would silently pay the wrong amount.

**How is the ingestion incremental?**
An `ops_ingested_files` table lists every file loaded. Each run lists the landing folder, skips names already logged and processes the rest in date order. On Databricks at scale I'd use Auto Loader, which keeps that state in its checkpoint.

**Why rebuild the commission fact every run instead of MERGE?**
It's small, it's deterministic, and a rule change has to re-price history anyway. At larger scale I'd recompute only the affected months, using the min and max dates of the changed orders and rules.

**What would you test first if commission totals looked wrong?**
The reconciliation output: if completed ≠ paid + unassigned, the logic dropped orders. If it balances, I'd look at `gold_unassigned_orders` by reason, then at `dim_agent` for an agent with overlapping versions.
