"""Lakehouse Lab · Data Engineering Full Course · FL11
Protect ShopFlow customer data: hashing, salting, masking, tokenisation, a secure view

Run from this folder with PySpark 4 + delta-spark (pip install pyspark delta-spark).
Each "# %%" block is one slide of the video; outputs in the video come from running exactly this code.
"""
import os, sys, json, shutil, glob, time
from pyspark.sql import SparkSession, functions as F
from delta import configure_spark_with_delta_pip
from delta.tables import DeltaTable
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
DATA = os.path.join(HERE, "..", "datasets", "shopflow", "csv")
os.makedirs(os.path.join(HERE, "work"), exist_ok=True); os.chdir(os.path.join(HERE, "work"))   # lab outputs go to ./work
spark = configure_spark_with_delta_pip(SparkSession.builder.appName("lakehouse-lab")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")).getOrCreate()

# %% The PII we're protecting
from shop import load
t = load(spark)
cust = t["customers"]
cust.select("customer_id", "first_name", "last_name", "email", "country").show(3)

# %% Attempt 1: an unsalted hash, then reverse it
hashed = cust.select("customer_id", F.sha2("email", 256).alias("email_hash"))
# an attacker guesses the email pattern and hashes 10,000 candidates
guesses = spark.range(1, 10001).select(F.concat(F.lit("user"), F.col("id"), F.lit("@example.com")).alias("guess"))
table = guesses.select("guess", F.sha2("guess", 256).alias("h"))
cracked = hashed.join(table, hashed.email_hash == table.h)
print(f"customers {hashed.count()} | with an email {hashed.filter('email_hash IS NOT NULL').count()} | reversed by guessing: {cracked.count()}")
cracked.select("customer_id", "guess").show(3)

# %% Fix: a secret salt (keyed hash)
SALT = os.environ.get("PII_SALT", "demo-salt-from-a-secret-scope")   # in production: a secret scope / key vault, never in code
safe = cust.select("customer_id", F.sha2(F.concat(F.lit(SALT), F.lower(F.trim("email"))), 256).alias("email_key"), "country", "segment")
table2 = guesses.select(F.sha2("guess", 256).alias("h"))
print("reversed now:", safe.join(table2, safe.email_key == table2.h).count(),
      "| still joinable: distinct keys", safe.filter("email_key IS NOT NULL").select("email_key").distinct().count())

# %% Masking for display
masked = cust.select("customer_id",
    F.concat(F.substring("first_name", 1, 1), F.lit("***")).alias("first_name"),
    F.regexp_replace("email", r"^(.).*(@.*)$", "$1***$2").alias("email"), "country")
masked.show(3)

# %% Tokenisation: reversible, but only through the vault
vault = cust.filter("email IS NOT NULL").select("email").distinct().withColumn("token", F.expr("uuid()"))
vault.write.format("delta").mode("overwrite").save("vault/email")          # locked down: only the PII team can read it
tokenised = cust.join(vault, "email").select("customer_id", "token", "country", "segment")
print("tokens", tokenised.count(), "| sample", tokenised.first().token)
back = tokenised.filter("customer_id = 1").join(spark.read.format("delta").load("vault/email"), "token").select("customer_id", "email")
back.show()

# %% One secure view, different results per role
def customers_for(role):
    email = {"pii_admin": F.col("email"), "support": F.regexp_replace("email", r"^(.).*(@.*)$", "$1***$2")}.get(role, F.lit(None))
    name = F.concat_ws(" ", "first_name", "last_name") if role == "pii_admin" else F.concat(F.substring("first_name", 1, 1), F.lit("***"))
    return cust.select("customer_id", name.alias("name"), email.alias("email"), "country")
for role in ["pii_admin", "support", "analyst"]:
    r = customers_for(role).filter("customer_id = 1").first()
    print(f"{role:10} -> {r.name:18} {str(r.email):24} {r.country}")
