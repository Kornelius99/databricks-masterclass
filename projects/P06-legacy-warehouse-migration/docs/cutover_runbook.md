# Cutover runbook (template)

## Before the parallel run
- [ ] Inventory: every legacy table, view, stored procedure and report, with an owner and a "migrate / retire" decision
- [ ] Translation rules written down (one row per legacy habit: padded keys, date formats, money units, codes, '' vs NULL)
- [ ] Recon spec per table, with the legacy-side SQL written by someone other than the person who wrote the migration
- [ ] Known differences listed and signed off by the business (here: KD-01, line rounding)

## Parallel run (both systems live)
- [ ] Nightly: incremental load, then recon. The job fails on any failed check.
- [ ] Exit criteria: 10 consecutive nights with zero failed checks, and every report owner has compared their report
- [ ] Performance: the new job finishes inside the batch window with room to spare (e.g. under 50%)

## Cutover day
1. Freeze changes in legacy (read-only).
2. Run a final incremental load and a final recon: zero failures.
3. Point the reports and downstream feeds at the lakehouse.
4. Keep legacy read-only for the agreed period (e.g. 90 days) for audit and rollback.

## Rollback
If a blocking issue appears in the first days, point reports back at legacy (still read-only, still correct up to the freeze),
fix, re-run the recon, and try again. This works only because legacy was frozen, not switched off.

## After
- [ ] Decommission legacy jobs; archive a final full extract to cloud storage
- [ ] Remove the soft-deleted rows from reporting views if the business agrees
- [ ] Move recon checks that still matter into ongoing data quality checks
