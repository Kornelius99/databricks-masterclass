-- dbt for Data Engineers · Module 3: Tests: generic and singular data tests, severity, unit tests, and dbt build
-- The code from the video, in the order it is shown.

-- ---- Investigate the first failure
select channel, count(*) as orders
from main.stg_orders
where channel not in ('web', 'mobile', 'store')
group by channel;

-- ---- Investigate the second failure
select count(*)                                   as customers,
       count(*) filter (where email is null)      as no_email,
       count(distinct email)                      as distinct_emails
from main.stg_customers;

