# Data dictionary: P04 real-time orders

## bronze_events
All fields as strings: `event_id, order_id, event_type, event_ts, customer_id, amount, country, channel`, plus
`_corrupt_record` (the whole line if it wasn't valid JSON), `_source_file`, `_arrival_ts` (from the file name) and `_ingested_at`.

## silver_quarantine
| Column | Meaning |
|---|---|
| row_key | sha2 of file + line: makes the insert idempotent |
| event_id, order_id, event_type | If they could be read |
| raw | The original line |
| reject_reason | `corrupt_json`, `missing_event_id`, `missing_order_id`, `unknown_event_type`, `bad_timestamp`, `amount_not_numeric` |
| _source_file, _arrival_ts | Where and when |

## silver_events (one row per event_id)
| Column | Type | Meaning |
|---|---|---|
| event_id | string | Unique id from the order service |
| order_id, customer_id | string | |
| event_type | string | created, paid, shipped, cancelled |
| status_rank | int | 1–4, breaks ties when two events share a timestamp |
| event_ts | timestamp | When it happened (event time) |
| amount | decimal(12,2) | Order value |
| country, channel | string | |
| _arrival_ts | timestamp | When the file arrived (processing time) |
| arrival_delay_min | int | `_arrival_ts - event_ts` in minutes: how late the event was |

## silver_orders (one row per order)
order_id, customer_id, country, channel, amount, `status` (from the newest event), status_rank, last_event_ts, `n_events` (all events received).

## gold_sales_10min (exact)
window_start, window_end, paid_orders, paid_amount, updated_at. Recomputed for every window a batch touches.

## gold_live_sales_10min (live)
window_start, window_end, paid_orders, paid_amount. Append-only; a window is written once the 20-minute watermark passes its end.

## ops_stream_progress
query, batch_id, input_rows, watermark, duration_ms, progress_ts: one row per micro-batch from `query.recentProgress`.
