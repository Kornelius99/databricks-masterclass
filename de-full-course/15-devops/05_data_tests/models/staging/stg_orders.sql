select order_id, customer_id, amount, status, loaded_at
from {{ ref('raw_orders') }}
where status <> 'TEST'                       -- test orders from the shop's QA team
qualify row_number() over (partition by order_id order by loaded_at desc) = 1
