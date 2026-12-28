"""Simulate updates in the source: customers are reclassified and move country."""
import duckdb
con = duckdb.connect("shopflow.duckdb")
con.sql("""update raw.customers set segment = 'business'
           where customer_id in (select customer_id from raw.customers
                                 where segment = 'consumer'
                                 order by customer_id limit 15)""")
con.sql("""update raw.customers set country = 'Canada'
           where customer_id in (select customer_id from raw.customers
                                 where country = 'USA'
                                 order by customer_id limit 10)""")
print("rows in raw.customers:", con.sql("select count(*) from raw.customers").fetchall()[0][0])
