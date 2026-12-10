# Data dictionary: P07 fleet telemetry

| Table | Key | Columns |
|---|---|---|
| bronze_telemetry | (append) | device_id, ts (string), speed_kmh, engine_temp_c, fuel_pct, lat, lon, _source_file |
| silver_quarantine | (append) | same + reject_reason: `missing_device_id`, `bad_timestamp`, `<column>_out_of_range` |
| silver_telemetry | device_id, ts | typed reading, valid ranges: temp −40..150 °C, speed 0..160 km/h, fuel 0..100 % |
| gold_device_hourly | device_id, hour | date, readings, avg_speed_kmh, max_engine_temp_c, min_fuel_pct, km_driven (speed × 5 min) |
| gold_overheat_events | device_id, start_ts | end_ts, readings (≥ 3 in a row above 110 °C), max_temp_c |
| ops_ingested_files | file_name | files already loaded |
| ops_replication_state (DR side) | table_name (append) | source_version copied, replicated_at |

## Config (`config/<env>.yml`)
| Key | Meaning | Validated |
|---|---|---|
| cloud | local, azure, aws, gcp | yes |
| region, data_residency | where the data lives, and where it may live | region and DR region must be in the list |
| landing, storage_root | raw files and tables | URI scheme must match the cloud |
| catalog | Unity Catalog `catalog.schema`; null = Delta folders | required key |
| dr.region / dr.storage_root / dr.catalog | secondary copy | different region and storage than primary |
