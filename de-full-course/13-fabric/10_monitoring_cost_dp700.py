# Microsoft Fabric · Module 10: Monitoring, performance tuning, capacity cost and the DP-700 exam
# The code from the video, in the order it is shown.

# ---- Settings worth knowing
# (shown, not run) Shown in the video, not run.
# # Native execution engine (environment or session)
# spark.conf.set("spark.native.enabled", "true")
# 
# # Fewer, bigger files on write; compact small files automatically
# spark.conf.set("spark.microsoft.delta.optimizeWrite.enabled", "true")
# spark.conf.set("spark.databricks.delta.autoCompact.enabled", "true")
# 
# # Read-heavy gold workspace: V-Order on
# spark.conf.set("spark.fabric.resourceProfile", "readHeavyForPBI")
# 
# # Broadcast the small dimension explicitly
# fact.join(F.broadcast(dim_product), "product_id")

