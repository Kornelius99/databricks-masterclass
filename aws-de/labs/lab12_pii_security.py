"""Lab 12: protect personal data: a secret key, stable pseudonyms, and a gate that blocks leaks."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import hashlib, hmac, re, secrets
from awsde import *
import parcelflow as pf

PII = {"email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "UK phone": re.compile(r"\+44[ \d]{9,}")}

def gate(name, rows):
    """Run before publishing. Looks at every value, not only at column names."""
    found = {k for x in rows for v in x.values() for k, rx in PII.items() if rx.search(str(v))}
    print(f"   gate on {name}: {'BLOCKED, found ' + ', '.join(sorted(found)) if found else 'clean'}")
    return not found

with local_aws():
    s3, sm, kms = make_lake(), client("secretsmanager"), client("kms")
    step("Encrypt the bucket by default with our own KMS key, and refuse plain HTTP")
    key = kms.create_key(Description="parcelflow lake")["KeyMetadata"]["Arn"]
    s3.put_bucket_encryption(Bucket=LAKE, ServerSideEncryptionConfiguration={"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms", "KMSMasterKeyID": key}, "BucketKeyEnabled": True}]})
    s3.put_bucket_policy(Bucket=LAKE, Policy=json.dumps({"Version": "2012-10-17", "Statement": [{"Sid": "HttpsOnly", "Effect": "Deny", "Principal": "*", "Action": "s3:*",
        "Resource": [f"arn:aws:s3:::{LAKE}", f"arn:aws:s3:::{LAKE}/*"], "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]}))
    check("default encryption", s3.get_bucket_encryption(Bucket=LAKE)["ServerSideEncryptionConfiguration"]["Rules"][0]["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"], "aws:kms")

    step("Replace emails with a keyed hash. The key lives in Secrets Manager, never in code.")
    sm.create_secret(Name="parcelflow/pseudonym-key", SecretString=secrets.token_hex(32))
    k = sm.get_secret_value(SecretId="parcelflow/pseudonym-key")["SecretString"].encode()
    token = lambda v: hmac.new(k, v.strip().lower().encode(), hashlib.sha256).hexdigest()[:24]
    raw = pf.customers()
    silver = [{"customer_id": c["customer_id"], "email_token": token(c["email"]), "city": c["city"]} for c in raw]
    check("same person, same token", token(" Customer00001@Example.com "), silver[0]["email_token"])
    check("different people, different tokens", len({x["email_token"] for x in silver}), len(raw))
    guess = hashlib.sha256(raw[0]["email"].encode()).hexdigest()[:24]
    check("a plain hash of a guessed email does not match", guess == silver[0]["email_token"], False)

    step("The publishing gate")
    check("raw customers pass", gate("raw customers", raw), False)
    check("silver customers pass", gate("silver customers", silver), True)
    leaky = [dict(silver[0], notes="call customer on +44 7700 900001")]
    check("a phone number hidden in a notes column passes", gate("silver with notes", leaky), False)
