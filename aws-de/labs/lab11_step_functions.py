"""Lab 11: orchestrate with Step Functions: publish a good day, stop a bad day, tell a person."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import time
from awsde import *

ASL = (pathlib.Path(__file__).resolve().parents[1] / "infra/daily_pipeline.asl.json").read_text()

with local_aws():
    runs, sqs, sfn = key_table("pipeline_runs"), client("sqs"), client("stepfunctions"); key_table("published_days")
    alerts, _ = queue("alerts")
    role = client("iam").create_role(RoleName="sfn", AssumeRolePolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Principal": {"Service": "states.amazonaws.com"}, "Action": "sts:AssumeRole"}]}))["Role"]["Arn"]
    import requests
    requests.post(f"http://127.0.0.1:{os.environ['MOTO_PORT']}/moto-api/config", json={"stepfunctions": {"execute_state_machine": True}}, timeout=10).raise_for_status()
    arn = sfn.create_state_machine(name="daily", definition=ASL, roleArn=role)["stateMachineArn"]
    runs.put_item(TableName="pipeline_runs", Item={"pk": {"S": "2026-12-12"}, "status": {"S": "RECONCILED"}})
    runs.put_item(TableName="pipeline_runs", Item={"pk": {"S": "2026-12-13"}, "status": {"S": "MISMATCH"}})

    def run(day):
        e = sfn.start_execution(stateMachineArn=arn, name=f"day-{day}", input=json.dumps({"day": day, "alert_queue": alerts}))["executionArn"]
        for _ in range(100):
            d = sfn.describe_execution(executionArn=e)
            if d["status"] != "RUNNING": return d["status"]
            time.sleep(.1)
        return "TIMEOUT"
    step("A good day"); check("2026-12-12", run("2026-12-12"), "SUCCEEDED")
    step("Numbers do not match"); check("2026-12-13", run("2026-12-13"), "FAILED")
    step("The load never ran"); check("2026-12-14", run("2026-12-14"), "FAILED")
    check("published days", [i["pk"]["S"] for i in runs.scan(TableName="published_days")["Items"]], ["2026-12-12"])
    got = []
    while m := sqs.receive_message(QueueUrl=alerts, MaxNumberOfMessages=10).get("Messages"):
        got += [x["Body"] for x in m]; [sqs.delete_message(QueueUrl=alerts, ReceiptHandle=x["ReceiptHandle"]) for x in m]
    check("alerts sent", sorted(got), ["Day 2026-12-13 was not published", "Day 2026-12-14 was not published"])
