"""D01: The Databricks platform explained

Every runnable example from the video, in order. Run it with:  python lesson.py
"""

# ---- Setup ------------------------------------------------------------
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip

# Local Spark with Delta Lake. On Databricks, delete this block: `spark` already exists.
builder = (SparkSession.builder.master("local[*]").appName("lakehouse-lab")
           .config("spark.ui.showConsoleProgress", "false")
           .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
           .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
spark = configure_spark_with_delta_pip(builder).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
import shutil
spark.conf.set("spark.sql.sources.default", "delta")
spark.sql("DROP SCHEMA IF EXISTS sales CASCADE")
shutil.rmtree("spark-warehouse/sales.db", ignore_errors=True)

# ---- catalog.schema.table, for real ------------------------------------
spark.sql("""
SHOW CATALOGS
""").show(truncate=False)

# ---- Create a schema and a table ---------------------------------------
spark.sql("""
CREATE SCHEMA IF NOT EXISTS sales
""")
spark.sql("""
CREATE TABLE sales.orders (order_id INT, country STRING, amount DECIMAL(10,2))
""")
spark.sql("""
INSERT INTO sales.orders VALUES (1, 'UK', 120.00), (2, 'India', 80.00), (3, 'UK', 45.50)
""")
spark.sql("""
SELECT country, SUM(amount) AS revenue
FROM spark_catalog.sales.orders
GROUP BY country ORDER BY revenue DESC
""").show(truncate=False)

# ---- What a table really is --------------------------------------------
d = spark.sql("DESCRIBE DETAIL sales.orders").first()
print("format:  ", d.format)
print("name:    ", d.name)
print("files:   ", d.numFiles)
print("location:", d.location.split("work/")[-1])
