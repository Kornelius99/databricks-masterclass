-- SQL for Data Engineering · Module 9: data quality checks, reconciliation and reading a query plan
-- The code from the video, in the order it is shown.

-- ---- Tests as queries
select 'orders.order_id unique' as test, count(*) - count(distinct order_id) as failures from raw.orders
union all select 'customers.email not null', count(*) filter (where email is null) from raw.customers
union all select 'order_items.quantity > 0', count(*) filter (where quantity <= 0) from raw.order_items
union all select 'orders -> customers exists', count(*) from raw.orders o
          where not exists (select 1 from raw.customers c where c.customer_id = o.customer_id)
union all select 'status accepted', count(*) filter (where status not in ('placed','shipped','delivered','cancelled')) from raw.orders;

-- ---- Reconcile source vs target
with src as (select count(*) n, sum(quantity * unit_price) amt from raw.order_items),
     tgt as (select count(*) n, sum(line_amount) amt
             from (select order_id, quantity * unit_price as line_amount from raw.order_items
                   where order_id in (select order_id from raw.orders where status <> 'cancelled')))
select src.n as source_rows, tgt.n as target_rows, src.n - tgt.n as diff_rows,
       src.amt - tgt.amt as diff_amount
from src, tgt;

