"""Databricks job entry point. Steps: pipeline | apply_policy | scan | retention."""
import os
import sys
from datetime import date

here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
sys.path.insert(0, os.path.join(here, "..", "src"))

from governance import policy, retention, scanner   # noqa: E402
from governance.lake import Lake, get_spark          # noqa: E402

step, catalog = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "workspace.claims"
p = policy.load(os.path.join(here, "..", "policy", "policy.yml"))
policy.validate(p)
if step == "pipeline":
    from governance.pipeline import main
    main(["--catalog", catalog, "--landing", f"/Volumes/{catalog.replace('.', '/')}/landing"])
elif step == "apply_policy":
    spark = get_spark()
    for stmt in policy.compile_sql(p, catalog).split(";\n"):
        body = "\n".join(l for l in stmt.splitlines() if not l.startswith("--")).strip()
        if body:
            spark.sql(body)
elif step == "scan":
    findings = scanner.scan(Lake(get_spark(), catalog=catalog), p)
    for f in findings:
        print(f)
    if findings:
        raise SystemExit(f"{len(findings)} classification finding(s): fix policy/policy.yml")
elif step == "retention":
    print(retention.enforce(Lake(get_spark(), catalog=catalog), p, date.today()))
else:
    raise SystemExit(f"unknown step {step}")
