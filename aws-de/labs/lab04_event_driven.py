"""Lab 4: S3 to SQS to Lambda: repeated events, one bad file, a dead-letter queue and a replay."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
from botocore.exceptions import ClientError
from urllib.parse import unquote_plus
from awsde import *
import parcelflow as pf

with local_aws():
    s3, sqs, ddb = make_lake(), client("sqs"), key_table("processed_files")
    dlq, dlq_arn = queue("parcels-dlq")
    q, q_arn = queue("parcels-landed", VisibilityTimeout="0", RedrivePolicy=json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3}))
    s3.put_bucket_notification_configuration(Bucket=LAKE, NotificationConfiguration={"QueueConfigurations": [
        {"QueueArn": q_arn, "Events": ["s3:ObjectCreated:*"], "Filter": {"Key": {"FilterRules": [{"Name": "prefix", "Value": "landing/"}]}}}]})
    loaded = []

    def handler(event, context=None):
        """The Lambda function. It reports only the failed messages, so good ones are not retried."""
        failed = []
        for m in event["Records"]:
            try:
                for rec in json.loads(m["body"]).get("Records", []):          # S3 also sends a test event with no Records
                    key = unquote_plus(rec["s3"]["object"]["key"])
                    got = s3.get_object(Bucket=LAKE, Key=key)
                    body, version = got["Body"].read().decode(), got["ETag"].strip('"')
                    if not body.startswith("parcel_id,"):
                        raise ValueError(f"no header row in {key}")
                    # Use the version we really read. A replayed event still carries the ETag of the old, broken file.
                    try:
                        ddb.put_item(TableName="processed_files", Item={"pk": {"S": f"{key}#{version}"}}, ConditionExpression="attribute_not_exists(pk)")
                    except ClientError as e:
                        if e.response["Error"]["Code"] != "ConditionalCheckFailedException": raise
                        print("   skipped, already loaded:", key); continue
                    loaded.append((key, body.count("\n") - 1))
            except Exception as e:
                print("   failed:", e); failed.append({"itemIdentifier": m["messageId"]})
        return {"batchItemFailures": failed}

    def poll():
        """What the Lambda service does for you: read a batch, call the function, delete the successes."""
        while got := sqs.receive_message(QueueUrl=q, MaxNumberOfMessages=10).get("Messages"):
            bad = {f["itemIdentifier"] for f in handler({"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in got]})["batchItemFailures"]}
            for m in got:
                if m["MessageId"] not in bad: sqs.delete_message(QueueUrl=q, ReceiptHandle=m["ReceiptHandle"])

    step("Three good files and one broken file arrive")
    days = list(pf.by_day(pf.parcels()).items())[:3]
    for d, rows in days:
        s3.put_object(Bucket=LAKE, Key=f"landing/{d}.csv", Body=pf.to_csv(rows))
    s3.put_object(Bucket=LAKE, Key="landing/broken.csv", Body=b"<html>502 Bad Gateway</html>")
    poll()
    check("files loaded", len(loaded), 3)
    check("rows loaded", sum(n for _, n in loaded), sum(len(r) for _, r in days))
    count = lambda u: int(sqs.get_queue_attributes(QueueUrl=u, AttributeNames=["ApproximateNumberOfMessages"])["Attributes"]["ApproximateNumberOfMessages"])
    check("broken file parked in the dead-letter queue", count(dlq), 1)

    step("The same file event is delivered again")
    s3.put_object(Bucket=LAKE, Key=f"landing/{days[0][0]}.csv", Body=pf.to_csv(days[0][1]))
    poll(); check("still three files loaded", len(loaded), 3)

    step("The source fixes the broken file. Replay the parked message.")
    s3.put_object(Bucket=LAKE, Key="landing/broken.csv", Body=pf.to_csv(days[0][1][:10]))
    poll()                                              # the new upload loads it
    m = sqs.receive_message(QueueUrl=dlq)["Messages"][0]
    sqs.send_message(QueueUrl=q, MessageBody=m["Body"]); sqs.delete_message(QueueUrl=dlq, ReceiptHandle=m["ReceiptHandle"])
    poll(); check("files loaded, and the replay was harmless", len(loaded), 4)
    check("dead-letter queue is empty", count(dlq), 0)
