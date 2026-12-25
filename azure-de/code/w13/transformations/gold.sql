CREATE MATERIALIZED VIEW gold_city_revenue AS
SELECT city, count(*) AS completed_trips, round(sum(fare_gbp), 2) AS revenue_gbp
FROM silver_trips WHERE status = 'completed' GROUP BY city;
