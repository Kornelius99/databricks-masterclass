"""Lab 2: five IAM tickets. Reproduce each AccessDenied, then fix it with the smallest permission that works."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
from botocore.exceptions import ClientError
from awsde import *

B = OBJ = f"arn:aws:s3:::{LAKE}"      # the bucket. Add /* or /folder/* for the objects inside it


def allow(actions, resource, effect="Allow", **condition):
    s = {"Effect": effect, "Action": actions, "Resource": resource}
    return dict(s, Condition=condition) if condition else s


def outcome(call):
    try:
        call(); return "allowed"
    except ClientError as e:
        return "denied" if e.response["Error"]["Code"] in ("AccessDenied", "403", "AccessDeniedException") else e.response["Error"]["Code"]


with local_aws():
    s3, iam = make_lake(), client("iam")
    s3.put_object(Bucket=LAKE, Key="silver/parcels/a.csv", Body=b"1")
    s3.put_object(Bucket=LAKE, Key="silver/payroll/a.csv", Body=b"secret")
    # an admin user, because the emulator checks every key once enforcement is on
    def user(name, *statements):
        iam.create_user(UserName=name)
        put(iam, name, *statements)
        k = iam.create_access_key(UserName=name)["AccessKey"]
        return k["AccessKeyId"], k["SecretAccessKey"]
    def put(api, name, *statements):
        api.put_user_policy(UserName=name, PolicyName="lab", PolicyDocument=json.dumps(
            {"Version": "2012-10-17", "Statement": list(statements)}))
    admin_iam = client("iam", *user("admin", allow("*", "*")))
    read = lambda c, k="silver/parcels/a.csv": lambda: c.get_object(Bucket=LAKE, Key=k)

    tickets = [
        ("Ticket 1: 'I can list the bucket but not read files'",
         [allow("s3:ListBucket", B), allow("s3:GetObject", B)],                       # wrong: bucket ARN on an object action
         [allow("s3:ListBucket", B), allow("s3:GetObject", OBJ + "/silver/parcels/*")],
         lambda c: read(c)),
        ("Ticket 2: 'I can read a file but listing fails'",
         [allow(["s3:ListBucket", "s3:GetObject"], OBJ + "/*")],                      # wrong: object ARN on a bucket action
         [allow("s3:ListBucket", B), allow("s3:GetObject", OBJ + "/silver/parcels/*")],
         lambda c: lambda: c.list_objects_v2(Bucket=LAKE)),
        ("Ticket 3: 'The Glue job reads but cannot write'",
         [allow("s3:GetObject", OBJ + "/*")],
         [allow("s3:GetObject", OBJ + "/silver/parcels/*"), allow("s3:PutObject", OBJ + "/gold/*")],
         lambda c: lambda: c.put_object(Bucket=LAKE, Key="gold/a.csv", Body=b"1")),
        ("Ticket 4: 'I have Allow, why am I denied?'",
         [allow("s3:GetObject", OBJ + "/*"), allow("s3:GetObject", OBJ + "/silver/*", "Deny")],   # explicit Deny always wins
         [allow("s3:GetObject", OBJ + "/*"), allow("s3:GetObject", OBJ + "/silver/payroll/*", "Deny")],
         lambda c: read(c)),
        ("Ticket 5: 'The retry job cannot clean up its temp files'",
         [allow("s3:PutObject", OBJ + "/tmp/*")],
         [allow(["s3:PutObject", "s3:DeleteObject"], OBJ + "/tmp/*")],
         lambda c: lambda: c.delete_object(Bucket=LAKE, Key="tmp/x")),
    ]
    people = []
    for n, (title, broken, fixed, action) in enumerate(tickets, 1):
        people.append((title, f"user{n}", user(f"user{n}", *broken), fixed, action))
    enforce_iam()
    for title, name, keys, fixed, action in people:
        step(title)
        c = client("s3", *keys)
        check("before", outcome(action(c)), "denied")
        put(admin_iam, name, *fixed)
        check("after ", outcome(action(c)), "allowed")
        check("payroll is still closed", outcome(read(c, "silver/payroll/a.csv")), "denied")
    enforce_iam(False)
