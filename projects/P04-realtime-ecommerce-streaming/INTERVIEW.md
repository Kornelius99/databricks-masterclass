# P04 interview kit: real-time orders

## The two-minute story
> "For a Black Friday sale I built the order-event pipeline on Spark Structured Streaming and Delta. Events land as JSON files and
> Auto Loader picks them up into bronze, keeping corrupt lines instead of failing. Silver runs in foreachBatch: an insert-only MERGE on
> the event id removes duplicates, and the order table only accepts an event if it's newer, so a payment that arrives after the shipment
> can't move an order backwards. Then I made a deliberate choice: two gold tables. The live one is a streaming aggregation with a
> 20-minute watermark: fast, bounded state, but a very late event is dropped. The exact one recomputes only the windows each batch touched
> from silver, so late data always lands. In the test data, one 999-dollar payment came 95 minutes late: live missed it, exact had it,
> and I can show the gap with one query. Every write is keyed, so a retried micro-batch changes nothing."

## CV bullets
- Built a streaming order pipeline (Structured Streaming, Auto Loader, Delta) with exactly-once results under at-least-once delivery, using insert-only MERGE in `foreachBatch` and idempotent `txnVersion` writes.
- Designed a live (watermarked, append-mode) and an exact (recompute-touched-windows) sales table, making the latency/completeness trade-off explicit and measurable.
- Handled out-of-order events with a conditional MERGE so order status never moves backwards; 11 acceptance tests including restart and batch-replay.

## Questions you'll get

**What is a watermark, and what happens to data later than it?**
The watermark is "the latest event time I've seen minus the delay I tolerate". Spark uses it to decide when a window is complete
(append mode emits it then) and when it can drop the state for it. An event older than the watermark is dropped by stateful operators.
That's the cost of bounded memory. In my project that's exactly what happened to the 95-minute-late payment in the live table.

**So how do you not lose late data?**
I don't rely on the watermark for the number that matters. The exact table is built in `foreachBatch`: I find the windows the new rows
belong to, recompute those windows from silver, and MERGE them. It works for any lateness, and it's cheap because only touched windows are recomputed.

**How do you get exactly-once?**
The source is replayable and the checkpoint records offsets, so Spark guarantees each batch is processed at least once. Exactly-once
comes from the sink being idempotent. Delta's own streaming sink is. In `foreachBatch` it's on me: I use MERGE on a key, or
`txnAppId` + `txnVersion` for appends, so Delta ignores a batch id it has already committed. One test replays a batch and checks nothing changes.

**dropDuplicates vs dropDuplicatesWithinWatermark vs MERGE?**
`dropDuplicates` on a stream keeps state forever unless the event time is in the key. `dropDuplicatesWithinWatermark` keeps state only
for the watermark period: right for "duplicates arrive within minutes". MERGE against the table catches duplicates of any age, at the cost of a join.
I use the watermark version for live and MERGE for silver.

**Events arrive out of order. How is the order status right?**
The MERGE into `silver_orders` has two `whenMatched` clauses. The first updates status only if the incoming event is newer
(event time, then a status rank for ties). The second always increments the event count. So `paid` arriving after `shipped` adds to the count but doesn't change the status.

**availableNow vs processingTime vs continuous job?**
`availableNow` processes everything that has arrived and stops; with a 5-minute schedule you get near-real-time at batch cost.
`processingTime="30 seconds"` keeps a cluster up for lower latency. The code is identical; only the trigger and the job type change. I'd start with availableNow and move only if the business needs seconds.

**How do you monitor a stream?**
Every micro-batch's progress (input rows, duration, watermark) goes to a table. I alert when batch duration grows faster than the
trigger interval (falling behind) and when the p95 arrival delay goes above the watermark (live numbers start to drift).

**What breaks if you change the query?**
The checkpoint stores state for the query plan. Adding a filter is usually fine; changing the aggregation keys or the stateful operators
needs a new checkpoint, which means re-processing from bronze. That's another reason the exact path rebuilds from silver.
