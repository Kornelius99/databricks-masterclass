"""Run this first: python code/setup_check.py"""
import importlib, shutil, subprocess, sys
from awsde import local_aws, make_lake, client, LAKE

ok = sys.version_info >= (3, 11)
print(f"[{'OK' if ok else 'FIX'}] Python {sys.version.split()[0]} (3.11 or newer)")
for m in ("boto3", "moto", "pyiceberg", "pyarrow", "duckdb", "pyspark"):
    try:
        print(f"[OK] {m} {getattr(importlib.import_module(m), '__version__', '')}")
    except ImportError:
        ok = False; print(f"[FIX] {m} is missing: pip install -r requirements.txt")
java = shutil.which("java")
if java:
    print("[OK]", [x for x in subprocess.run([java, "-version"], capture_output=True, text=True).stderr.splitlines() if "version" in x][0])
else:
    ok = False; print("[FIX] Java 17 or newer is needed for labs 6 and 16")
with local_aws():
    make_lake().put_object(Bucket=LAKE, Key="hello.txt", Body=b"hi")
    print("[OK] local S3 works:", client("s3").get_object(Bucket=LAKE, Key="hello.txt")["Body"].read().decode())
print("Ready." if ok else "Fix the lines marked FIX, then run this again.")
sys.exit(0 if ok else 1)
