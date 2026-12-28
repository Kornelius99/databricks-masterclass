# Section 5: Streaming

## 5.1 Do you need streaming?
Before we build a stream, ask one question: **what will somebody do differently if the data is one minute old and not one hour old?**

A driver is going to the wrong address: one minute matters. The weekly revenue report: it doesn't.

Streaming costs more to run and more to fix. A batch every fifteen minutes is often enough. Saying this in an interview shows experience.

## 5.2 Kinesis Data Streams
A stream is a motorway. The lanes are called **shards**. The data waits on the road for a time that you choose: one day by default, and up to one year. Different readers can read the same data, each at its own speed. That's the big difference from a queue. In a queue, a message is gone after it's handled. In a stream, you can go back and read it again.

Each shard takes one megabyte or 1,000 records per second in, whichever comes first, and gives two megabytes per second out.

Which lane does a record take? You give each record a **partition key**. The same key always goes to the same shard. Inside one shard, records stay in order. Between shards, there's no order.

So the key decides two things: order and balance.

Use the depot as the key, and there are only six values. London is busy, so London's shard is full while another one is empty. This is a **hot shard**. The producer sees throttling errors, even though the stream as a whole has plenty of room.

Use the parcel ID, and there are thousands of values. The load spreads out, and each parcel's own events stay in order. That's the order we need.

**Capacity.** In provisioned mode you choose the number of shards, and you pay for them all day, even when they're empty. In on-demand mode, AWS adjusts it. But on-demand doesn't fix a bad key. One key still goes to one shard.

## 5.3 Which streaming service?
**Kinesis Data Streams**: AWS's own stream. Easy to start, and it works well with Lambda.

**Amazon MSK**: managed Kafka. Choose it if your company already uses Kafka or needs its tools.

**Amazon Data Firehose**: a delivery van. It takes events, groups them and drops them in S3, Redshift or an Iceberg table. No reader code to write. If you only need "events into S3", start here.

**Managed Service for Apache Flink**: for calculations while the data is moving, such as "more than five failed scans in ten minutes".

You can put them together: Kinesis takes the events, Firehose saves the raw copy in S3, and Lambda or Flink reacts now.

## 5.4 Late, twice and out of order
A driver scans a parcel at 10:58 in a tunnel with no signal. The scanner sends it at 12:10. Which hour does it belong to?

**Event time** is when it happened: 10:58. **Processing time** is when we received it: 12:10. Business questions nearly always mean event time.

So when can we close the ten o'clock hour? If we close it at eleven, we miss this scan. If we wait for ever, nobody gets a number. We choose a waiting time. In Flink and Spark it's called a **watermark**.

Careful: it's the same word as in batch loading, but the meaning is different. In lab 3, a watermark was the last change we had read. Here it means "I don't expect events older than this."

How long should you wait? Measure it. Look at how late your events really are, and choose with the business. Send anything later to a side table, and don't throw it away silently.

Records can also come twice. The producer sends, the network drops the answer, and it sends again. So give each event its own ID, and count each ID once.

### Lab 10: the hot shard and the late scans
**Ticket:** "One shard is throttled, and hourly counts are too low."

With the depot as the key, the busiest shard gets 840 of the 1,525 records. One shard gets none at all.

We change the key to the parcel ID. The busiest shard now has 394. Every record arrived.

Next, the counts. If we don't wait, we drop 22 late events. With a three-hour wait, we drop none.

And 25 events came twice. We count each ID once: 1,525 becomes 1,500. The hourly numbers match the truth.

On real AWS: watch two metrics. `WriteProvisionedThroughputExceeded` shows a hot shard or too few shards. Iterator age shows how far your reader is behind. If it keeps growing, your reader is too slow, and in the end you lose data.

**Interview question:** How do you choose a partition key, and what are the two things it controls?
