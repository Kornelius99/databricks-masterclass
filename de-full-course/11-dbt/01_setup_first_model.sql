-- dbt for Data Engineers · Module 1: Setup, project anatomy, profiles, loading raw data, and your first model
-- The code from the video, in the order it is shown.

-- ---- Query the model
select channel, count(*) as orders
from main.stg_orders
group by channel
order by orders desc;

