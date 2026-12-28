-- a PAID or SHIPPED order can't have a negative amount (refunds can)
select * from {{ ref('stg_orders') }}
where status in ('PAID', 'SHIPPED') and amount < 0
