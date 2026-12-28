-- dbt for Data Engineers · Module 5: Jinja, macros, run_query, packages, and documentation with lineage
-- The code from the video, in the order it is shown.

-- ---- The report
select strftime(month, '%Y-%m') as month,
       mobile_revenue, store_revenue, web_revenue,
       unknown_revenue, total_revenue
from main.monthly_channel_revenue
order by month desc
limit 6;

