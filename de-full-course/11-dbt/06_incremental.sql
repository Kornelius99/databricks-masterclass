-- dbt for Data Engineers · Module 6: Incremental models: is_incremental(), late data, duplicates, unique_key, full refresh
-- The code from the video, in the order it is shown.

-- ---- Reconcile with the source
select
    (select count(distinct event_id) from main.stg_web_events) as source_events,
    (select count(*) from main.fct_web_events)                 as model_rows,
    (select count(*) - count(distinct event_id)
       from main.fct_web_events)                               as duplicate_rows;

-- ---- Reconcile again
select
    (select count(distinct event_id) from main.stg_web_events) as source_events,
    (select count(*) from main.fct_web_events)                 as model_rows,
    (select count(*) - count(distinct event_id)
       from main.fct_web_events)                               as duplicate_rows;

