"""Lab 9: a star schema with customer history (SCD type 2), so old revenue stays with the old city."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "code"))
import duckdb, pyarrow as pa
from awsde import check, step
import parcelflow as pf

con = duckdb.connect()                      # DuckDB stands in for Redshift. sql/redshift_star.sql has the Redshift version.
con.register("parcels", pa.Table.from_pylist([dict(x, service_level=x.get("service_level")) for x in pf.clean_parcels()]))
old = pf.customers(); active = {x["customer_id"] for x in pf.clean_parcels() if x["booked_at"] < "2026-12-08" and x["status"] == "delivered"}
movers = [c["customer_id"] for c in old if c["city"] == "London" and c["customer_id"] in active][:40]
new = [dict(c, city="Leeds") if c["customer_id"] in movers else c for c in old]
con.register("customers_v1", pa.Table.from_pylist(old)); con.register("customers_v2", pa.Table.from_pylist(new))

step("Load customers, then 40 of them move from London to Leeds on 8 December")
con.execute("""create sequence k; create table dim_customer as
  select nextval('k') customer_key, customer_id, city, date '2026-01-01' valid_from, date '9999-12-31' valid_to, true is_current from customers_v1""")
SCD2 = ["""update dim_customer d set valid_to = date '2026-12-08', is_current = false
           from customers_v2 s where d.customer_id = s.customer_id and d.is_current and d.city <> s.city""",
        """insert into dim_customer select nextval('k'), s.customer_id, s.city, date '2026-12-08', date '9999-12-31', true
           from customers_v2 s left join dim_customer d on d.customer_id = s.customer_id and d.is_current where d.customer_id is null"""]
def load():
    con.execute("begin"); [con.execute(q) for q in SCD2]; con.execute("commit")
one = lambda q: con.execute(q).fetchone()[0]
load(); check("rows in the dimension", one("select count(*) from dim_customer"), 1540)
load(); check("rows after running it again", one("select count(*) from dim_customer"), 1540)
check("customers with more than one current row", one("select count(*) from (select customer_id from dim_customer where is_current group by 1 having count(*) > 1)"), 0)

step("Build the fact table. Each parcel uses the customer row that was true on that day.")
con.execute("""create table fact_parcel as select p.parcel_id, d.customer_key, p.depot_id, p.booked_at::date booked_date, p.price_gbp::decimal(10,2) price_gbp
  from parcels p join dim_customer d on d.customer_id = p.customer_id and p.booked_at::date >= d.valid_from and p.booked_at::date < d.valid_to where p.status = 'delivered'""")
delivered = sum(x["status"] == "delivered" for x in pf.clean_parcels())
check("fact rows = delivered parcels (no fan-out, nothing lost)", one("select count(*) from fact_parcel"), delivered)

step("What goes wrong without history")
right = one("select sum(price_gbp) from fact_parcel join dim_customer using (customer_key) where city = 'London'")
wrong = one("select sum(price_gbp) from fact_parcel f join dim_customer o using (customer_key) join customers_v2 c on c.customer_id = o.customer_id where c.city = 'London'")
print(f"   London revenue with history £{right:,.2f} | using today's city £{wrong:,.2f} | wrongly moved £{right - wrong:,.2f}")
check("today's city understates London", right > wrong, True)
