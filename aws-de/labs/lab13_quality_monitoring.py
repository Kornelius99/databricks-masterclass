"""Lab 13: data quality checks that become CloudWatch metrics, with one clear alert."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
from datetime import datetime, timedelta, timezone
from awsde import *
import parcelflow as pf

def measure(rows, expected_day, now):
    ids = [x["parcel_id"] for x in rows]
    newest = max((x["booked_at"] for x in rows), default="1900-01-01 00:00:00")
    return {"RowCount": len(rows), "DuplicateRows": len(ids) - len(set(ids)),
            "InvalidRows": sum(not x["depot_id"] or float(x["price_gbp"]) <= 0 for x in rows),
            "HoursSinceNewest": round((now - datetime.strptime(newest, pf.TS)).total_seconds() / 3600, 1),
            "WrongDayRows": sum(x["booked_at"][:10] != expected_day for x in rows)}

RULES = {"RowCount": lambda v: v >= 600, "DuplicateRows": lambda v: v == 0, "InvalidRows": lambda v: v == 0,
         "HoursSinceNewest": lambda v: v <= 6, "WrongDayRows": lambda v: v == 0}
failures = lambda m: sorted(k for k, ok in RULES.items() if not ok(m[k]))

with local_aws():
    cw, days = client("cloudwatch"), pf.by_day(pf.clean_parcels())
    good = sorted(days["2026-12-14"], key=lambda x: x["booked_at"])      # time order, so a cut-off export loses the afternoon
    now = datetime(2026, 12, 15, 2)
    cases = {"good day": good, "empty file": [], "file sent twice": good + good, "yesterday's file again": days["2026-12-13"],
             "half the file": good[: len(good) // 2]}
    want = {"good day": [], "empty file": ["HoursSinceNewest", "RowCount"], "file sent twice": ["DuplicateRows"],
            "yesterday's file again": ["HoursSinceNewest", "WrongDayRows"], "half the file": ["HoursSinceNewest", "RowCount"]}
    step("Same rules, five different days")
    stamp = datetime.now(timezone.utc)
    for name, rows in cases.items():
        m = measure(rows, "2026-12-14", now); bad = failures(m)
        cw.put_metric_data(Namespace="ParcelFlow", MetricData=[{"MetricName": "FailedChecks", "Timestamp": stamp, "Value": len(bad),
                                                                "Dimensions": [{"Name": "Case", "Value": name}]}])
        check(name, bad, want[name])
    step("One alarm on FailedChecks. Missing data also counts as a problem.")
    cw.put_metric_alarm(AlarmName="parcels-daily-quality", Namespace="ParcelFlow", MetricName="FailedChecks", Statistic="Maximum",
                        Dimensions=[{"Name": "Case", "Value": "good day"}], Period=86400, EvaluationPeriods=1, Threshold=0,
                        ComparisonOperator="GreaterThanThreshold", TreatMissingData="breaching")
    a = cw.describe_alarms(AlarmNames=["parcels-daily-quality"])["MetricAlarms"][0]
    check("missing data", a["TreatMissingData"], "breaching")
    pts = cw.get_metric_statistics(Namespace="ParcelFlow", MetricName="FailedChecks", Dimensions=[{"Name": "Case", "Value": "empty file"}],
                                   StartTime=stamp - timedelta(hours=1), EndTime=stamp + timedelta(hours=1), Period=3600, Statistics=["Maximum"])["Datapoints"]
    check("metric stored for the empty file", pts[0]["Maximum"], 2.0)
