# SQL for Data Engineering · Module 9: data quality checks, reconciliation and reading a query plan
# The code from the video, in the order it is shown.

# ---- Read the plan: what does the engine do?
plan = db.execute("""explain select c.country, count(*) from raw.orders o
                     join raw.customers c using (customer_id)
                     where o.status = 'cancelled' group by 1""").fetchall()[0][1]
print("\n".join(l for l in plan.splitlines() if any(k in l for k in ("╭─", "Table:", "Filters", "Conditions", "Aggregates"))))

