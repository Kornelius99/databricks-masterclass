{% set channels = get_distinct_values(ref('stg_orders'), 'channel') %}

select
    date_trunc('month', order_date) as month,
    {% for channel in channels %}
    sum(case when channel = '{{ channel }}' then revenue else 0 end) as {{ channel }}_revenue,
    {% endfor %}
    sum(revenue) as total_revenue
from {{ ref('fct_orders') }}
where is_completed
group by 1
order by 1
