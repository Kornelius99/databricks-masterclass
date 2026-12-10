# Disaster recovery runbook

**Targets:** RPO 1 hour (replication runs after every hourly load) · RTO 2 hours (switch config, redeploy, verify).

## Normal operation
- Every hourly run: `medallion` task, then `replicate_to_dr` (Change Data Feed → MERGE into the DR catalog).
- `replicate.verify()` compares row counts and an order-independent checksum of every table; the task fails if they differ.
- `ops_replication_state` in the DR catalog shows the last source version copied per table.

## Region outage
1. Confirm the primary region is down (cloud status page, failed job runs).
2. In `config/<env>.yml` swap `storage_root`/`catalog` with the `dr:` block (or deploy a `<env>_dr` config).
3. `databricks bundle deploy -t <target>` against the DR workspace (Terraform created it in the DR region; keep it warm).
4. Point the landing feed at the DR landing location; resume the hourly job.
5. Tell users: data is complete up to `max(replicated_at)`; anything after it is replayed from landing when the region returns.

## Fail back
Run the replication in the other direction (DR → primary) until verify passes, then switch the config back. Never run both
regions as primary at once: two writers on two copies = two different truths.

## Test it
A DR plan that hasn't been tested is a hope. Run a failover drill every quarter; the tests in this project run a small one on every commit.
