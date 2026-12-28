-- Data Modelling for Data Engineers · Module 7: modelling in a lakehouse: medallion layers, One Big Table, Data Vault
-- The code from the video, in the order it is shown.

-- ---- One Big Table, built from the star
create view obt_sales as
select d.date, d.week_start, d.weekday, c.city, c.country, p.product_name, p.category,
       f.order_id, f.status, f.quantity, f.amount
from fct_order_line f
join dim_date d using (date_key) join dim_customer c using (customer_key) join dim_product p using (product_key);
select count(*) as rows, count(distinct order_id) as orders, sum(amount) as amount from obt_sales;

