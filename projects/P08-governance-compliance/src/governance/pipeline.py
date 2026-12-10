"""Load the claims data into silver and gold. Small on purpose: this project is about who may see it."""
from __future__ import annotations

from pyspark.sql import functions as F

from governance.lake import Lake


def run(lake: Lake, landing: str) -> dict:
    r = lake.spark.read.option("header", True)
    claims = (r.csv(f"{landing}/claims.csv")
              .withColumn("amount", F.col("amount").cast("decimal(12,2)"))
              .withColumn("filed_date", F.to_date("filed_date")))
    last = claims.groupBy("customer_id").agg(F.max("filed_date").alias("last_claim_date"))
    cust = (r.csv(f"{landing}/customers.csv").join(last, "customer_id", "left")
            .select("customer_id", "full_name", "national_id", "email", "region", "last_claim_date"))
    lake.write(cust, "silver_customers")
    lake.write(claims.select("claim_id", "customer_id", "region", "claim_type", "amount", "status", "filed_date",
                             "adjuster_id", "notes"), "silver_claims")
    monthly = (lake.read("silver_claims").groupBy(F.trunc("filed_date", "month").alias("month_start"), "region", "claim_type")
               .agg(F.count("*").alias("claims"), F.sum("amount").alias("total_amount")))
    lake.write(monthly, "gold_claims_monthly")
    return {"customers": lake.read("silver_customers").count(), "claims": lake.read("silver_claims").count()}


def main(argv=None) -> None:
    import argparse
    from governance import policy
    from governance.lake import get_spark
    ap = argparse.ArgumentParser()
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog")
    ap.add_argument("--compile-sql", help="write the Unity Catalog SQL for the policy to this file")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    print(run(lake, a.landing))
    if a.compile_sql:
        with open(a.compile_sql, "w") as f:
            f.write(policy.compile_sql(policy.load(), a.catalog or "workspace.claims"))


if __name__ == "__main__":
    main()
