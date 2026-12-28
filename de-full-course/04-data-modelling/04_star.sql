-- Data Modelling for Data Engineers · Module 3: the star schema, the same question in fewer joins, and proving it matches
-- The code from the video, in the order it is shown.

-- ---- The same question on the star
select c.country, p.category, sum(f.amount) as revenue
from fct_order_line f
join dim_customer c using (customer_key)
join dim_product p  using (product_key)
where f.status <> 'cancelled'
group by 1, 2 order by revenue desc limit 6;

-- ---- Prove it: star = source
with star as (
    select c.country, p.category, sum(f.amount) as revenue
    from fct_order_line f join dim_customer c using (customer_key) join dim_product p using (product_key)
    where f.status <> 'cancelled' group by 1, 2),
src as (
    select c.country, p.category, sum(i.quantity * i.unit_price) as revenue
    from raw.order_items i join raw.orders o using (order_id)
    join raw.customers c using (customer_id) join raw.products p using (product_id)
    where o.status <> 'cancelled' group by 1, 2)
select count(*) as groups, count(*) filter (where star.revenue is distinct from src.revenue) as mismatches
from star full join src using (country, category);

-- ---- Slicing by time is now trivial
select d.week_start, d.is_weekend, count(distinct f.order_id) as orders, sum(f.amount) as revenue
from fct_order_line f join dim_date d using (date_key)
where f.status <> 'cancelled' and d.week_start between '2026-11-02' and '2026-11-16'
group by 1, 2 order by 1, 2;

