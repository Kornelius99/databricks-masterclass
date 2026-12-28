# Snowflake · Module 8: Python with Snowpark (DataFrames, UDFs, stored procedures) and dbt on Snowflake
# The code from the video, in the order it is shown.

# ---- Connect and build a DataFrame
# (shown, not run) Shown in the video, not run.
# from snowflake.snowpark import Session
# from snowflake.snowpark.functions import col, sum as sum_, count, to_date
# 
# session = Session.builder.config("connection_name", "shopflow").create()
# # ~/.snowflake/connections.toml holds account, user, private key, role, warehouse
# 
# orders = session.table("shopflow.silver.orders")
# daily = (orders.filter(col("status") != "CANCELLED")
#                .group_by(to_date(col("order_ts")).alias("order_date"))
#                .agg(count("*").alias("orders"), sum_("amount").alias("revenue"))
#                .sort(col("order_date").desc()))
# 
# daily.show(5)                                  # runs the query, prints 5 rows
# print(daily.queries["queries"][-1])            # the SQL Snowpark generated

# ---- Write results back
# (shown, not run) Shown in the video, not run.
# daily.write.save_as_table("shopflow.gold.daily_revenue_sp", mode="overwrite")
# 
# # append new rows
# new_rows.write.save_as_table("shopflow.silver.orders_quarantine", mode="append")
# 
# # pandas only for SMALL results
# top10 = daily.limit(10).to_pandas()
# 
# # MERGE from Python
# target = session.table("shopflow.silver.orders")
# target.merge(updates, target["order_id"] == updates["order_id"],
#              [when_matched().update({"status": updates["status"]}),
#               when_not_matched().insert({"order_id": updates["order_id"],
#                                          "status": updates["status"]})])

# ---- A Python UDF (and a vectorized one)
# (shown, not run) Shown in the video, not run.
# from snowflake.snowpark.functions import udf, pandas_udf
# from snowflake.snowpark.types import StringType, PandasSeriesType
# import pandas as pd
# 
# @udf(name="shopflow.silver.normalize_phone", is_permanent=True,
#      stage_location="@shopflow.silver.udf_stage", replace=True,
#      packages=["phonenumbers"])
# def normalize_phone(raw: str) -> str:
#     import phonenumbers
#     try:
#         n = phonenumbers.parse(raw, "DE")
#         return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
#     except Exception:
#         return None
# 
# @pandas_udf(name="shopflow.silver.clean_name", is_permanent=True,
#             stage_location="@shopflow.silver.udf_stage", replace=True,
#             input_types=[PandasSeriesType(StringType())],
#             return_type=PandasSeriesType(StringType()))
# def clean_name(s: pd.Series) -> pd.Series:
#     return s.str.strip().str.title()

