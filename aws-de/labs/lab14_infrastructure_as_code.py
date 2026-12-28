"""Lab 14: deploy the platform from code: lint it, deploy dev, deploy prod, compare them."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import subprocess
from awsde import *

INFRA = pathlib.Path(__file__).resolve().parents[1] / "infra"
step("Lint both templates before anything is deployed")
r = subprocess.run([sys.executable, "-c", "import sys; from cfnlint.runner import main; sys.exit(main())", str(INFRA / "platform.yaml"), str(INFRA / "glue_job.yaml"), "--regions", REGION], capture_output=True, text=True)
print(r.stdout + r.stderr or "   no problems found"); check("cfn-lint exit code", r.returncode, 0)

with local_aws():
    cf = client("cloudformation"); body = (INFRA / "platform.yaml").read_text()
    for env in ("dev", "prod"):
        step(f"Deploy {env} from the same file")
        cf.create_stack(StackName=f"parcelflow-{env}", TemplateBody=body, Parameters=[{"ParameterKey": "Env", "ParameterValue": env}], Capabilities=["CAPABILITY_IAM"])
        s = cf.describe_stacks(StackName=f"parcelflow-{env}")["Stacks"][0]
        out = {o["OutputKey"]: o["OutputValue"] for o in s["Outputs"]}
        check("status", s["StackStatus"], "CREATE_COMPLETE"); print("   lake:", out["LakeName"])
        # The emulator does not apply bucket versioning from CloudFormation. Real AWS does, so check it there.
        dlq = client("sqs").get_queue_attributes(QueueUrl=out["LandedQueue"], AttributeNames=["RedrivePolicy"])["Attributes"]["RedrivePolicy"]
        check("queue sends bad messages to its dead-letter queue", json.loads(dlq)["deadLetterTargetArn"].endswith(f"parcels-landed-dlq-{env}"), True)
        check("Kinesis shards", client("kinesis").describe_stream_summary(StreamName=f"scans-{env}")["StreamDescriptionSummary"]["OpenShardCount"], {"dev": 1, "prod": 4}[env])
