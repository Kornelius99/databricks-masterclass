-- Microsoft Fabric · Module 8: Serving gold to Power BI: semantic models, Direct Lake, DAX and gold data tests
-- The code from the video, in the order it is shown.

-- ---- Build the date dimension
CREATE OR REPLACE TABLE lh_gold.dim_date USING DELTA AS
SELECT CAST(date_format(d, 'yyyyMMdd') AS INT) AS date_key,
       d                                       AS date,
       year(d)                                 AS year,
       date_format(d, 'MMM')                   AS month,
       date_format(d, 'EEEE')                  AS weekday,
       dayofweek(d) IN (1, 7)                  AS is_weekend
FROM (SELECT explode(sequence(DATE'2026-01-01', DATE'2027-12-31')) AS d);

SELECT * FROM lh_gold.dim_date WHERE date BETWEEN '2026-12-04' AND '2026-12-07';

