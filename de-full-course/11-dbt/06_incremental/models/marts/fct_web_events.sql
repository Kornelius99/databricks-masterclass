{{ config(
    materialized='incremental',
    unique_key='event_id',
    on_schema_change='append_new_columns'
) }}

with events as (
    select * from {{ ref('stg_web_events') }}

    {% if is_incremental() %}
    -- re-read the last 3 days: catches events that arrive late
    where event_at > (select max(event_at) - interval 3 day from {{ this }})
    {% endif %}
)

select
    event_id,
    customer_id,
    event_at,
    cast(event_at as date) as event_date,
    event_type
from events
-- the source can re-send an event: keep one row per event_id
qualify row_number() over (partition by event_id order by event_at) = 1
