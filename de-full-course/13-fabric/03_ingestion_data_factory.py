# Microsoft Fabric · Module 3: Getting data in: pipelines, copy jobs, Dataflow Gen2, mirroring, metadata-driven loads
# The code from the video, in the order it is shown.

# ---- The control table
control = spark.createDataFrame([
    ("orders",    "Files/landing/orders",    True,  None),
    ("customers", "Files/landing/customers", True,  None),
    ("products",  "Files/landing/products",  False, None)],
    "source STRING, folder STRING, enabled BOOLEAN, last_file STRING")
control.write.format("delta").mode("overwrite").saveAsTable("ctl_sources")

spark.table("ctl_sources").show(truncate=False)

# ---- Load one source, incrementally
def load_source(source, folder, last_file):
    files = sorted(f for f in os.listdir(folder) if f > (last_file or ""))
    if not files:
        return 0, last_file                      # nothing new: do nothing
    df = (spark.read.option("header", True)
               .csv([f"{folder}/{f}" for f in files])
               .withColumn("_source_file", F.col("_metadata.file_name"))
               .withColumn("_ingested_at", F.current_timestamp()))
    df.write.format("delta").mode("append").saveAsTable(f"{source}_raw")
    return spark.table(f"{source}_raw").where(F.col("_source_file").isin(files)).count(), files[-1]

# ---- The ForEach loop, with a load log
def run_ingestion():
    log = []
    for r in spark.table("ctl_sources").where("enabled").collect():
        rows, last = load_source(r.source, r.folder, r.last_file)
        if rows:
            spark.sql(f"UPDATE ctl_sources SET last_file = '{last}' WHERE source = '{r.source}'")
        log.append((r.source, rows, last))
    spark.createDataFrame(log, "source STRING, rows LONG, watermark STRING") \
         .withColumn("run_at", F.current_timestamp()) \
         .write.format("delta").mode("append").saveAsTable("ctl_load_log")
    for s, n, w in log: print(f"{s:<10} rows={n:<3} watermark={w}")

run_ingestion()

# ---- Run it again: tomorrow's file, and nothing twice
md.add_day(".", "2026-12-03")        # a new orders file lands overnight
run_ingestion()
print()
spark.sql("SELECT source, rows, watermark FROM ctl_load_log ORDER BY run_at, source").show(truncate=False)

# ---- Notebook parameters and exit values
# (shown, not run) Shown in the video, not run.
# # Cell 1, marked as "parameters" cell: the pipeline overrides these values
# run_date = "2026-12-01"
# source   = "orders"
# 
# # ... load and transform ...
# 
# # Last cell: return a result to the pipeline
# notebookutils.notebook.exit(json.dumps({"rows": rows, "watermark": last}))
# 
# # In the pipeline:  @json(activity('Load').output.result.exitValue).rows

