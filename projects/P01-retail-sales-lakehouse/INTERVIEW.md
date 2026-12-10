# How to talk about P01 in an interview

## The 2-minute version
> "I built a medallion lakehouse for a six-store retail chain that sends daily sales files.
> The files had real problems: re-sent batches, returns keyed in as negative sales, unknown products and non-numeric prices.
> Bronze keeps the raw data as strings with the file name and load time, so nothing breaks the load.
> Silver casts and validates. Every rejected row goes to a quarantine table with a reason instead of being dropped,
> and exact duplicates are removed. Gold gives revenue by day, store and category for a Databricks SQL dashboard.
> Every layer overwrites only the day it's processing, so reruns are safe, and every run reconciles:
> bronze rows equal duplicates plus quarantine plus silver, and gold revenue equals silver revenue, or the job fails.
> On a week of data it caught all 164 bad rows and 105 duplicates, and the tests prove a rerun doesn't double revenue."

## CV bullets
- Built a PySpark + Delta Lake medallion pipeline (bronze/silver/gold) for daily retail sales across 6 stores, deployed as a scheduled Databricks job with Asset Bundles.
- Designed a quarantine pattern with typed reject reasons; caught 100% of planted data issues (164 bad rows, 105 duplicates per week) with zero silent drops.
- Made daily loads idempotent with Delta `replaceWhere` and added automated reconciliation (row and revenue) that fails the run on any mismatch; covered by 6 acceptance tests in CI.

## Questions you'll get, and strong answers

**Why keep bronze as strings?**
If bronze applied types, one `N/A` price would fail the whole load or quietly become null. Strings mean bronze always loads, and validation happens in one visible place, with a reason per row.

**Why not just drop the bad rows?**
Dropped rows are invisible money. Quarantine lets the business see and fix them, and it makes reconciliation possible: every bronze row is accounted for.

**How do you make the pipeline idempotent?**
Each run for a day overwrites only that day's partition with `replaceWhere "sale_date = '…'"`. Running a day twice gives the same result. I have a test that reruns a day and checks totals didn't change.

**What's the difference between `replaceWhere` and `MERGE` here?**
`replaceWhere` replaces a whole slice, which fits "the file for a day is the truth for that day". `MERGE` updates individual keys, which fits changing records like customers. For daily snapshot files, replacing the day is simpler and faster.

**How do you deduplicate, and what if two rows share an order id but differ?**
Exact duplicates (re-sent rows) are removed with `dropDuplicates` on all business columns. If the same `order_id` still appears twice with different values, that's a real conflict, so both go to quarantine as `conflicting_order_id` rather than me guessing which is right.

**How would you know if the pipeline lost data?**
Reconciliation runs at the end of every load: `bronze = duplicates + quarantine + silver` and `gold revenue = silver revenue`. A mismatch raises an error, so the job fails and alerts. Results go to `ops_run_log`.

**How would this scale to 10,000 stores?**
Files would arrive per store or per hour, so I'd use Auto Loader for incremental file discovery, partition by date, keep `replaceWhere` per date (or switch to `MERGE` on order id if files overlap), and run on job compute sized to the daily volume.

**What would you add next?**
An alert when the rejection rate passes a threshold, data contracts with the till team, and a late-file process where a corrected file for an old day replaces that day.
