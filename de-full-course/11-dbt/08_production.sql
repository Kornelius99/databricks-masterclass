-- dbt for Data Engineers · Module 8: Production: environments, selectors, slim CI with state:modified, orchestration, checklist
-- The code from the video, in the order it is shown.

-- ---- Same code, two environments
select table_schema, count(*) as relations
from information_schema.tables
where table_schema in ('main', 'prod')
group by table_schema
order by table_schema;

