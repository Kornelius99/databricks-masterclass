"""Lab 1: build the S3 data lake: zones, protection, and getting a deleted file back."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
from awsde import *
import parcelflow as pf

with local_aws():
    step("Create a private, versioned bucket")
    s3 = make_lake()
    s3.put_public_access_block(Bucket=LAKE, PublicAccessBlockConfiguration=dict(
        BlockPublicAcls=True, IgnorePublicAcls=True, BlockPublicPolicy=True, RestrictPublicBuckets=True))
    s3.put_bucket_versioning(Bucket=LAKE, VersioningConfiguration={"Status": "Enabled"})
    s3.put_bucket_lifecycle_configuration(Bucket=LAKE, LifecycleConfiguration={"Rules": [
        {"ID": "archive-landing", "Status": "Enabled", "Filter": {"Prefix": "landing/"},
         "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}, {"Days": 180, "StorageClass": "GLACIER"}]},
        {"ID": "expire-old-versions", "Status": "Enabled", "Filter": {"Prefix": ""},
         "NoncurrentVersionExpiration": {"NoncurrentDays": 30}}]})
    check("public access blocked", s3.get_public_access_block(Bucket=LAKE)["PublicAccessBlockConfiguration"]["BlockPublicPolicy"], True)

    step("Land 14 daily files, one folder per day")
    for day, rows in pf.by_day(pf.parcels()).items():
        s3.put_object(Bucket=LAKE, Key=f"landing/parcels/dt={day}/parcels.csv", Body=pf.to_csv(rows))
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=LAKE, Prefix="landing/parcels/")["Contents"]]
    print("  ", keys[0], "...", keys[-1])
    check("files landed", len(keys), 14)

    step("Someone deletes 10 December. Get it back.")
    key = "landing/parcels/dt=2026-12-10/parcels.csv"
    before = s3.get_object(Bucket=LAKE, Key=key)["Body"].read()
    s3.delete_object(Bucket=LAKE, Key=key)
    check("files visible after the delete", s3.list_objects_v2(Bucket=LAKE, Prefix="landing/parcels/")["KeyCount"], 13)
    marker = s3.list_object_versions(Bucket=LAKE, Prefix=key)["DeleteMarkers"][0]
    s3.delete_object(Bucket=LAKE, Key=key, VersionId=marker["VersionId"])   # remove the delete marker
    check("file restored, same bytes", s3.get_object(Bucket=LAKE, Key=key)["Body"].read() == before, True)
