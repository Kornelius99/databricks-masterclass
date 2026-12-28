# Microsoft Fabric · Module 8: Serving gold to Power BI: semantic models, Direct Lake, DAX and gold data tests
# The code from the video, in the order it is shown.

# ---- Test gold before the model refreshes
checks = {
  "fact grain: one row per order":
      "SELECT count(*) - count(DISTINCT order_id) FROM lh_gold.fact_sales",
  "no orphan customer keys":
      """SELECT count(*) FROM lh_gold.fact_sales f LEFT ANTI JOIN lh_gold.dim_customer c
         ON f.customer_key = c.customer_key""",
  "one current row per customer":
      """SELECT count(*) FROM (SELECT customer_id FROM lh_gold.dim_customer
         WHERE is_current GROUP BY customer_id HAVING count(*) > 1)""",
  "every order date in dim_date":
      """SELECT count(*) FROM lh_gold.fact_sales f LEFT ANTI JOIN lh_gold.dim_date d
         ON f.order_date = d.date""",
}
for name, sql in checks.items():
    bad = spark.sql(sql).first()[0]
    print(f"{'PASS' if bad == 0 else 'FAIL'}  {name:<32} bad rows: {bad}")

# ---- Revenue reconciles from silver to gold
silver = spark.sql("""SELECT sum(o.quantity * p.price) FROM lh_silver.orders o
                      JOIN lh_silver.products p USING (product_id)""").first()[0]
gold = spark.sql("SELECT sum(amount) FROM lh_gold.fact_sales").first()[0]
print(f"silver revenue: {silver:.2f}")
print(f"gold revenue  : {gold:.2f}")
print("PASS" if abs(silver - gold) < 0.01 else "FAIL", "revenue reconciles")

# ---- Semantic link: test a measure from a notebook
# (shown, not run) Shown in the video, not run.
# import sempy.fabric as fabric
# 
# df = fabric.evaluate_measure(
#     dataset="SM_Sales",
#     measure="Revenue",
#     groupby_columns=["dim_customer[city]"])
# 
# assert round(df["Revenue"].sum(), 2) == gold_total, "model total differs from gold"

