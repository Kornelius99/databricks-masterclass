# P04 · Real-time e-commerce orders (Structured Streaming)

**Level:** intermediate to senior · **Stack:** Spark Structured Streaming, Auto Loader, Delta Lake MERGE in `foreachBatch`, watermarks · **Runs on:** laptop or Databricks Free Edition

It's Black Friday. The shop's order service drops a small JSON file of events every few minutes:
`created`, `paid`, `shipped`, `cancelled`. The business wants a **live sales tile** on the big screen, and finance wants the
**exact** number the next morning. Both must survive what real event streams do:

- **at-least-once delivery**: the same event is sent twice;
- **out-of-order events**: `paid` arrives after `shipped` for the same order;
- **late events**: one payment shows up 95 minutes after it happened;
- **bad lines**: half-written JSON, an event type nobody told you about, an event with no order id;
- **restarts**: the job stops and must carry on exactly where it left off.

## Architecture

```mermaid
flowchart LR
  F[events_*.json<br>every 10 min] -->|file source / Auto Loader<br>checkpoint| B[bronze_events<br>raw + corrupt lines]
  B -->|foreachBatch| Q[silver_quarantine]
  B -->|foreachBatch<br>MERGE insert-only| E[silver_events<br>one row per event]
  E --> O[silver_orders<br>MERGE: newer event wins]
  E --> X[gold_sales_10min<br>EXACT: recompute touched windows]
  B -->|watermark 20 min<br>dropDuplicatesWithinWatermark<br>window 10 min, append| L[gold_live_sales_10min<br>LIVE]
  B & E & L -.-> P[ops_stream_progress]
```

## Two answers on purpose: live and exact
| | `gold_live_sales_10min` | `gold_sales_10min` |
|---|---|---|
| Built by | streaming aggregation with a 20-minute watermark, append mode | `foreachBatch`: recompute only the windows this batch touched, then MERGE |
| State | bounded: Spark forgets windows older than the watermark | none: reads silver |
| Late events | dropped if later than the watermark | always included |
| When a window appears | once the watermark passes its end | as soon as data arrives, updated later if needed |
| Used by | the big screen | finance, reconciliation |

This is the trade-off every streaming interview asks about, and here you can see it in the data.

## How each problem is handled
| Problem | Fix | Where |
|---|---|---|
| Duplicates | `MERGE` insert-only on `event_id` (silver); `dropDuplicatesWithinWatermark` (live) | `_events`, `live_query` |
| Out-of-order | `silver_orders` only takes an event if it is newer (`event_ts`, then status rank) | `_orders` |
| Late events | exact gold recomputes the touched window from silver, however late | `_exact_sales` |
| Bad lines | JSON `PERMISSIVE` mode keeps the line in `_corrupt_record`; silver quarantines it with a reason | `bronze_query`, `parse` |
| Restarts | checkpoints per query; `availableNow` processes what arrived and stops | `run` |
| A retried micro-batch | every write is keyed (MERGE) or uses `txnAppId` + `txnVersion`, so replaying a batch is a no-op | `bronze_query`, `process_silver_batch` |
| "Is it healthy?" | every micro-batch's rows, duration and watermark go to `ops_stream_progress` | `_log_progress` |

## Run it locally
```bash
pip install -r ../../requirements.txt
export PYTHONPATH=src
python -m orders_rt.generate --deliver 6                   # the first hour of files arrives
python -m orders_rt.pipeline                                # process them and stop
python -m orders_rt.generate --deliver 6                   # the next hour arrives
python -m orders_rt.pipeline                                # restarts from the checkpoint, reads only the new files
pytest
```

## Results (12 files, 181 orders, seed 5)
```
wave 1   6 files  bronze 301 rows   silver 301   live 301
wave 2   6 files  bronze 201 rows   silver 201   live 201      <- restart read only new files
rerun    0 files  0 rows everywhere
```
- **502 lines** in: **483 events** stored, **13 re-sent duplicates** ignored, **6 bad lines** quarantined (3 corrupt JSON, 2 unknown event type, 1 missing order id).
- **181 orders**: 111 shipped, 28 paid, 32 cancelled, 10 created. **6 orders** had `paid` arrive after `shipped`; all 6 are correctly `shipped`.
- Exact vs live, first window:

| Window | Exact | Live | Why |
|---|---|---|---|
| 10:00–10:10 | 15 orders, 4,911.75 | 14 orders, 3,912.75 | the 999.00 payment arrived 95 min late, beyond the 20-min watermark |
| 10:10–11:10 (6 windows) | identical | identical | duplicates removed inside the watermark |
| 11:10–11:40 | present | not yet | the watermark hasn't passed these windows; live emits them later |

## Acceptance checks (`pytest`, 11 tests)
| Check | Test |
|---|---|
| bronze = quarantined + events + re-sent | `test_every_event_line_is_accounted_for` |
| each bad line has the right reason | `test_bad_lines_are_quarantined_with_a_reason` |
| a re-delivered event is stored once | `test_redelivered_events_are_stored_once` |
| status is right even when events arrive out of order | `test_order_status_is_right_even_when_events_arrive_out_of_order` |
| event counts per order add up across batches | `test_events_per_order_are_counted_across_batches` |
| exact sales equal the truth, late event included | `test_exact_sales_match_the_truth_including_the_late_event` |
| live drops only the event beyond the watermark | `test_live_stream_drops_only_the_event_beyond_the_watermark` |
| a restart reads only new files | `test_restart_reads_only_new_files` |
| a rerun with no new files does nothing | `test_rerun_with_no_new_files_does_nothing` |
| a retried micro-batch changes nothing | `test_a_retried_micro_batch_changes_nothing` |
| progress and watermark are logged | `test_progress_is_logged_with_the_watermark` |

## Run it on Databricks
1. Run [`sql/00_setup_databricks.sql`](sql/00_setup_databricks.sql). With `--catalog`, the bronze query uses **Auto Loader** (`cloudFiles`) instead of the plain file source; nothing else changes.
2. From `deploy/`: `databricks bundle deploy -t dev`, then `databricks bundle run orders_stream -t dev`. The job runs every 5 minutes with `availableNow`; switch to `continuous:` for always-on.
3. [`sql/reports.sql`](sql/reports.sql) has the live tile, the exact number, the live-vs-exact gap, the funnel and stream health. [`sql/checks.sql`](sql/checks.sql) must return zero rows.

## What to say about it
See [INTERVIEW.md](INTERVIEW.md). Tables and columns: [docs/data_dictionary.md](docs/data_dictionary.md).

## Make it yours
- Read from Kafka or Event Hubs instead of files: only `bronze_query` changes (`format("kafka")`).
- Rebuild silver and gold as a Lakeflow Declarative Pipeline (`@dp.table`, expectations) and compare the two.
- Add a stream-stream join of `paid` to `shipped` with a time bound to measure dispatch time.
- Alert when `p95(arrival_delay_min)` goes above the watermark: that is the moment live numbers start to drift.
