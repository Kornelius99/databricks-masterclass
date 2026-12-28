-- dbt for Data Engineers · Module 2: Sources, freshness, staging models, ref() and the DAG
-- The code from the video, in the order it is shown.

-- ---- Revenue by category
select category,
       count(*)               as order_lines,
       sum(line_revenue)      as revenue,
       sum(line_revenue - line_cost) as margin
from main.int_order_lines
group by category
order by revenue desc;

