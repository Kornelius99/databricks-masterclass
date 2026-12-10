# P06 interview kit: legacy warehouse migration

## The two-minute story
> "I migrated a legacy SQL warehouse to Databricks. Extraction is JDBC: big tables are read in parallel ranges on the key, and
> during the parallel run I load incrementally on last_modified with a watermark, plus a key-only read to catch the hard deletes
> the legacy purge jobs make. Every legacy habit (padded keys, text dates, money in cents, status codes, empty strings) is
> translated in one function. But the real deliverable was the reconciliation framework: for each table a hand-written query on the legacy side,
> compared with the lakehouse on counts, sums, date ranges, nulls, and a row hash that names the exact key and column that differ,
> plus parity for the report the business trusts. It found four real bugs in my own first version, including float-versus-decimal rounding,
> which we documented as a known difference with a one-cent tolerance. The nightly job fails on any recon failure, and the cutover
> criterion was ten clean nights in a row."

## CV bullets
- Migrated a legacy SQL warehouse to Delta Lake with partitioned JDBC extraction, watermark-based incremental loads, MERGE with `whenNotMatchedBySource`, and soft deletes for legacy hard deletes.
- Built a config-driven reconciliation framework (counts, sums, ranges, nulls, row hashes, report parity) that pinpoints differing rows and columns; it caught 4 migration defects before go-live.
- Defined cutover criteria and runbook (parallel run, known-differences register, freeze and rollback plan); 14 automated tests including sabotage tests that prove the framework detects errors.

## Questions you'll get

**How do you prove a migration is correct?**
Layers. Cheap aggregates first (counts, distinct keys, sums, min/max dates, null counts), because they catch most problems in seconds.
Then a row-level hash compare on the key, which finds the exact rows and columns. Then report parity for the reports people actually use.
And the legacy side of each check is written independently; if both sides used my translation code, a bug in it would reconcile perfectly.

**Why do counts and sums pass but the row hash fails?**
Because a changed value doesn't change a count, and a changed text column isn't in any sum. One test changes a single email out of
500 customers: every aggregate passes, and the hash names `C000042`, column `email`.

**How do you read a 2-billion-row table over JDBC?**
Partitioned reads: `partitionColumn`, `lowerBound`, `upperBound`, `numPartitions`. Spark sends one range query per partition in
parallel. Pick an indexed, evenly distributed numeric key, get the bounds first, and don't use so many partitions that you overload the source.
For the initial load of very large tables, an export to files (bcp, unload) is often faster than JDBC.

**How do you do incremental extraction from a system without CDC?**
`last_modified > watermark`, with the watermark saved only after a successful load, and set to the max value actually read, not the
clock (clocks differ, and a transaction can commit after you read). Child tables without a timestamp are re-read through their
changed parents. Hard deletes are invisible to a watermark, so I do a key-only comparison and soft-delete what's gone.
If the source has CDC (SQL Server CDC, Oracle GoldenGate, Debezium), use it instead.

**What is whenNotMatchedBySource and why did you need it?**
It acts on target rows that have no match in the source. When an order is re-read and one of its lines is gone in legacy, the line
must be removed here. But the source only contains the changed orders, so the clause is scoped with a condition to those orders;
without that condition it would delete every line of every other order.

**What's a known difference and who decides?**
A difference you understand and the business accepts, written down with an id, a tolerance and a reason. Engineering explains it;
the report owner signs it off. Mine was rounding: legacy floats sometimes round x.xx5 down. A tolerance without a register is how real errors get hidden.

**When do you switch legacy off?**
After the exit criteria are met (for example ten clean nights and report owner sign-off), and even then legacy goes read-only for a
period, not off. That's your rollback.
