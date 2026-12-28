"""Local AWS for the course. Every lab talks to `moto`, an open-source AWS emulator, through the normal boto3 SDK.

The same boto3 calls work on real AWS: use boto3.client("s3") without endpoint_url and with your own profile.
The keys below are dummy values for the emulator. They are not secrets.
"""
import json, logging, os, socket, sys
from contextlib import contextmanager

REGION = "eu-west-2"
ACCOUNT = "123456789012"
LAKE = "parcelflow-lake-dev"
_state = {}


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def local_aws():
    """Start a fresh, empty AWS on this machine. It disappears when the block ends."""
    port = _free_port()
    os.environ["MOTO_PORT"] = str(port)           # Step Functions tasks call back to this port
    for k in ("NO_PROXY", "no_proxy"):
        os.environ[k] = "127.0.0.1,localhost," + os.environ.get(k, "")
    import requests
    from moto.server import ThreadedMotoServer
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    logging.getLogger("moto").setLevel(logging.CRITICAL)
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=port, verbose=False)
    server.start()
    _state["url"] = f"http://127.0.0.1:{port}"
    try:
        requests.post(_state["url"] + "/moto-api/reset", timeout=10)
        yield _state["url"]
    finally:
        server.stop()
        _state.clear()


def client(service, key="test", secret="test"):
    import boto3
    return boto3.client(service, region_name=REGION, endpoint_url=_state["url"],
                        aws_access_key_id=key, aws_secret_access_key=secret)


def make_lake(name=LAKE):
    s3 = client("s3")
    s3.create_bucket(Bucket=name, CreateBucketConfiguration={"LocationConstraint": REGION})
    return s3


def arrow_fs():
    """S3 filesystem for PyArrow, so Parquet goes to and from the (emulated) bucket."""
    from pyarrow import fs
    return fs.S3FileSystem(endpoint_override=_state["url"], region=REGION, access_key="test", secret_key="test")


def iceberg_catalog():
    """PyIceberg on the Glue Data Catalog. On real AWS keep only type, region and warehouse."""
    from pyiceberg.catalog import load_catalog
    return load_catalog("glue", **{
        "type": "glue", "warehouse": f"s3://{LAKE}/warehouse",
        "glue.endpoint": _state["url"], "glue.region": REGION,
        "glue.access-key-id": "test", "glue.secret-access-key": "test",
        "s3.endpoint": _state["url"], "s3.region": REGION,
        "s3.access-key-id": "test", "s3.secret-access-key": "test"})


def enforce_iam(on=True):
    """Turn the emulator's permission checks on or off."""
    import requests
    requests.post(_state["url"] + "/moto-api/reset-auth", data="0" if on else "inf", timeout=10).raise_for_status()


def queue(name, **attrs):
    sqs = client("sqs")
    url = sqs.create_queue(QueueName=name, Attributes=attrs)["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    return url, arn


def key_table(name, key="pk"):
    ddb = client("dynamodb")
    ddb.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
                     KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
                     AttributeDefinitions=[{"AttributeName": key, "AttributeType": "S"}])
    return ddb


def step(text):
    print(f"\n== {text}")


def check(label, actual, expected):
    """Every lab proves its result. A wrong number stops the lab."""
    ok = actual == expected
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}: {actual}" + ("" if ok else f" (expected {expected})"))
    if not ok:
        raise AssertionError(f"{label}: got {actual!r}, expected {expected!r}")
