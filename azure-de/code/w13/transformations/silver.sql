-- latest version of each trip, standardised, negative fares removed
CREATE MATERIALIZED VIEW silver_trips AS
SELECT trip_id, initcap(trim(city)) AS city, status, fare_gbp, updated_at
FROM (SELECT *, row_number() OVER (PARTITION BY trip_id ORDER BY updated_at DESC) AS rn FROM bronze_trips)
WHERE rn = 1 AND (fare_gbp IS NULL OR fare_gbp >= 0);
