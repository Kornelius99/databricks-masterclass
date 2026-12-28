select o.order_id, o.customer_id, c.city, cast(o.amount as varchar) as amount, cast(o.loaded_at as date) as order_date
from {{ ref('stg_orders') }} o
left join {{ ref('stg_customers') }} c using (customer_id)
