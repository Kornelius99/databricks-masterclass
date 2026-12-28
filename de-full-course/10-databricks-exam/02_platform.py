# Databricks Data Engineer Associate Exam Prep · Section 1: the Databricks Intelligence Platform: compute, catalogs, managed vs external tables
# The code from the video, in the order it is shown.

# ---- Managed vs external tables
spark.sql("CREATE TABLE managed_t (id INT) USING DELTA")
spark.sql(f"CREATE TABLE external_t (id INT) USING DELTA LOCATION '{PROJECT}/lake/external_t'")
for t in ("managed_t", "external_t"):
    spark.sql(f"INSERT INTO {t} VALUES (1)")
    typ = spark.sql(f"DESCRIBE EXTENDED {t}").where("col_name = 'Type'").first()["data_type"]
    print(t, typ)
spark.sql("DROP TABLE managed_t"); spark.sql("DROP TABLE external_t")
print("managed files left:", os.path.exists("spark-warehouse/managed_t"))
print("external files left:", os.path.exists("lake/external_t/_delta_log"))

