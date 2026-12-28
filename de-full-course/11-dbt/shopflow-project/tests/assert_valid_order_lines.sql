-- every order line must have a positive quantity
-- and a discount between 0% and 50%. Returns the rows that break the rule.
select
    order_id,
    line_no,
    quantity,
    discount_pct
from {{ ref('stg_order_items') }}
where quantity <= 0
   or discount_pct < 0
   or discount_pct > 0.5
