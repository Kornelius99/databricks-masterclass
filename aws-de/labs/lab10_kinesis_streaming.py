"""Lab 10: Kinesis scanner events: a hot shard, duplicates and events that arrive late."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from awsde import *
import parcelflow as pf

with local_aws():
    kin, events = client("kinesis"), pf.scans()
    def send(stream, key):
        kin.create_stream(StreamName=stream, ShardCount=4)
        for i in range(0, len(events), 500):                      # put_records takes 500 records at most
            r = kin.put_records(StreamName=stream, Records=[{"Data": json.dumps(e).encode(), "PartitionKey": e[key]} for e in events[i:i + 500]])
            assert r["FailedRecordCount"] == 0                    # on real AWS: retry the failed records
    def read(stream):
        out, per_shard = [], Counter()
        for s in kin.list_shards(StreamName=stream)["Shards"]:
            it = kin.get_shard_iterator(StreamName=stream, ShardId=s["ShardId"], ShardIteratorType="TRIM_HORIZON")["ShardIterator"]
            per_shard[s["ShardId"][-1]] = 0
            while True:
                r = kin.get_records(ShardIterator=it, Limit=1000)
                if not r["Records"]: break
                out += [json.loads(x["Data"]) for x in r["Records"]]; per_shard[s["ShardId"][-1]] += len(r["Records"]); it = r["NextShardIterator"]
        return out, per_shard

    step("Partition key = depot_id: only six values, and London is busy")
    send("scans-hot", "depot_id"); _, hot = read("scans-hot")
    print("   records per shard:", dict(hot))
    step("Partition key = parcel_id: many values, still in order for each parcel")
    send("scans", "parcel_id"); got, even = read("scans")
    print("   records per shard:", dict(even))
    check("the busiest shard got quieter", max(even.values()) < max(hot.values()), True)
    check("every record arrived", len(got), len(events))

    step("Count scans per hour. Deduplicate on event_id, use event time, wait 3 hours for late events.")
    p = lambda s: datetime.strptime(s, pf.TS)
    def count_by_hour(wait):
        seen, windows, dropped, clock = set(), defaultdict(int), 0, datetime.min
        for e in sorted(got, key=lambda e: (e["arrival_time"], e["event_id"])):   # replay in arrival order
            if e["event_id"] in seen: continue
            seen.add(e["event_id"]); t = p(e["event_time"]); clock = max(clock, t)
            hour = t.replace(minute=0, second=0)
            if hour + timedelta(hours=1) + wait <= clock: dropped += 1; continue  # this window is already closed
            windows[hour] += 1
        return dict(windows), dropped
    truth = Counter(p(e["event_time"]).hour for e in {e["event_id"]: e for e in events}.values())
    strict, lost = count_by_hour(timedelta(0)); patient, lost2 = count_by_hour(timedelta(hours=3))
    print(f"   no waiting: {sum(strict.values())} counted, {lost} late events dropped")
    check("events dropped with a 3 hour wait", lost2, 0)
    check("hourly counts match the truth", {h.hour: n for h, n in patient.items()}, dict(truth))
