# P02 · Telecom sales commission platform

**Level:** beginner to intermediate · **Stack:** PySpark, Delta Lake MERGE, SCD Type 2, Databricks Jobs · **Runs on:** laptop or Databricks Free Edition

A telecom sells mobile and broadband through 23 field agents in three teams. Every month the business has to pay commission,
and every month someone asks "why is my commission wrong?". The usual reasons:

- an order was **counted twice** because the batch was re-sent;
- an order was **cancelled after it was paid** (a clawback) and nobody noticed;
- an agent **moved team mid-month**, and the report used today's team instead of the team on the day of the sale;
- the rates were **hard-coded** in SQL, so a Black Friday campaign needed a code release.

This project fixes all four, and proves it with tests.

## Architecture

```mermaid
flowchart LR
  A[agents_YYYYMMDD.csv<br>weekly snapshot] --> D[dim_agent<br>SCD Type 2]
  O[orders_YYYYMMDD.csv<br>new + updated orders] --> B[bronze_orders<br>append, + source file]
  B --> S[silver_orders<br>MERGE: latest version wins]
  R[commission_rules.csv<br>product, team, dates, priority] --> F
  S --> F[fact_commission<br>team at time of sale + best rule]
  D --> F
  F --> M[gold_commission_monthly]
  F -.->|unknown agent / no rule / two rules tie| U[gold_unassigned_orders]
  L[ops_ingested_files] -.- B
```

## How it works
| Step | What it does | Why |
|---|---|---|
| Incremental ingest | Loads only files not yet in `ops_ingested_files` | Re-running the job is always safe |
| `dim_agent` (SCD2) | A team or region change closes the old row (`valid_to`) and opens a new one | Commission must use the team **on the order date** |
| `silver_orders` | Deduplicates each batch, then `MERGE` where `updated_at` is newer | Pending → completed → cancelled is handled; duplicates can't double-pay |
| Rules engine | Joins each completed order to every matching rule, keeps the highest priority | Rates live in a table; a campaign is a new row, not a release |
| Unassigned | Unknown agent, no matching rule, or two rules tied | Never silently dropped and never guessed |
| Reconciliation | completed sales = paid + unassigned; no order paid twice | The job fails before payroll sees a wrong number |

## Run it locally
```bash
pip install -r ../../requirements.txt
export PYTHONPATH=src
python -m commission.generate --landing landing --weeks 8
python -m commission.pipeline --landing landing --root lakehouse
pytest
```

## Results (8 weeks, seed 11)
```
loaded agents 2026-10-12  {'new': 1, 'changed': 0}
loaded agents 2026-10-19  {'new': 0, 'changed': 2}     <- two agents moved team
loaded agents 2026-11-02  {'new': 0, 'changed': 1}
completed 4,564 orders = paid 4,521 + unassigned 43 (unknown agent)   RECONCILED
```
| Month | Orders paid | Sales value | Commission |
|---|---|---|---|
| 2026-10 | 2,278 | 928,371.09 | 53,247.21 |
| 2026-11 | 2,243 | 911,946.46 | 55,219.02 |

One agent moved from North to Enterprise on 19 October. Their October statement correctly shows **two lines**:
77 orders under North (standard rates) and 52 under Enterprise (the 7% mobile uplift). The Black Friday rule paid 60 instead of 40
on 105 broadband orders between 20 and 30 November, with no code change.

## Acceptance checks (`pytest`, 10 tests)
| Check | Test |
|---|---|
| Completed sales = paid + unassigned (count and value) | `test_completed_sales_equal_paid_plus_unassigned` |
| No agent is paid twice for one order | `test_no_order_is_paid_twice` |
| Silver holds the latest version of every order | `test_silver_keeps_the_latest_version_of_every_order` |
| Cancelled orders (including clawbacks) are never paid | `test_cancelled_orders_are_never_paid` |
| Commission uses the team at the time of the sale | `test_commission_uses_the_team_at_the_time_of_the_sale` |
| Orders from unknown agents are unassigned, not lost | `test_orders_from_unknown_agents_are_unassigned_not_lost` |
| A campaign rule wins inside its dates only | `test_campaign_rule_wins_inside_its_dates` |
| A rerun loads nothing and changes nothing | `test_rerun_loads_nothing_new_and_changes_nothing` |
| Changing a rate needs no code change | `test_changing_a_rate_needs_no_code_change` |
| Two rules with the same priority are flagged, not guessed | `test_two_rules_with_the_same_priority_are_flagged_not_guessed` |

## Run it on Databricks
1. Run [`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql) and upload `landing/` to the volume.
2. `cd deploy && databricks bundle deploy -t dev && databricks bundle run commission_weekly -t dev`
3. Payroll report and audit queries: [`sql/reports.sql`](sql/reports.sql), [`sql/checks.sql`](sql/checks.sql).

## Make it yours
- Add a **clawback report**: orders paid in a closed month that were later cancelled, to recover next month.
- Add **tiered commission** (a higher rate after 50 sales a month) as rules, not code.
- Recompute only the months touched by new data instead of the full history.

Files: [data dictionary](docs/data_dictionary.md) · [interview guide](INTERVIEW.md)
