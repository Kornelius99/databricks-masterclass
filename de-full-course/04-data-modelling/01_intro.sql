-- Data Modelling for Data Engineers · What data modelling is, OLTP vs OLAP, and why raw tables are hard to report on
-- The code from the video, in the order it is shown.

-- ---- The source: a normalised shop database
select table_name, estimated_size as approx_rows, column_count
from duckdb_tables() where schema_name = 'raw' order by table_name;

-- ---- A simple question, on raw tables
select c.country, p.category, sum(i.quantity * i.unit_price) as revenue
from raw.order_items i
join raw.orders o    on o.order_id = i.order_id
join raw.customers c on c.customer_id = o.customer_id
join raw.products p  on p.product_id = i.product_id
where o.status <> 'cancelled'
group by 1, 2 order by revenue desc limit 6;

