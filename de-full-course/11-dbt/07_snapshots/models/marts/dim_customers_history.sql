-- grain: one row per customer per version (SCD Type 2)
select
    customer_id,
    country,
    lower(segment) as segment,
    -- the first version is valid "since forever", not since the first snapshot ran
    case when dbt_valid_from = min(dbt_valid_from) over (partition by customer_id)
         then timestamp '1900-01-01' else dbt_valid_from end   as valid_from,
    coalesce(dbt_valid_to, timestamp '9999-12-31')            as valid_to,
    dbt_valid_to is null                                       as is_current
from {{ ref('customers_snapshot') }}
