-- Run in each workspace; only the catalog name differs (fleet_dev / fleet_prod / fleet_dr).
-- 1. Fleet today: distance and peak temperature per truck
SELECT device_id, sum(km_driven) AS km, max(max_engine_temp_c) AS peak_temp_c, min(min_fuel_pct) AS lowest_fuel_pct
FROM fleet_dev.telemetry.gold_device_hourly WHERE date = current_date() GROUP BY device_id ORDER BY km DESC;

-- 2. Overheating episodes (send to maintenance)
SELECT device_id, start_ts, end_ts, readings, max_temp_c FROM fleet_dev.telemetry.gold_overheat_events ORDER BY start_ts DESC;

-- 3. Sensor health: rejected readings per reason per day
SELECT to_date(ts) AS day, reject_reason, count(*) FROM fleet_dev.telemetry.silver_quarantine GROUP BY ALL ORDER BY 1, 2;

-- 4. DR lag: how far behind is the secondary? (run in the DR workspace)
SELECT table_name, max(source_version) AS replicated_version, max(replicated_at) AS last_replicated
FROM fleet_dr.telemetry.ops_replication_state GROUP BY table_name;
