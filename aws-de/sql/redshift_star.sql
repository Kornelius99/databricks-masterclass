-- Amazon Redshift version of Lab 9. The lab runs the same logic on DuckDB; this file is for a real Redshift
-- workgroup and has NOT been run in this repo. Replace the bucket name and the role ARN.
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE gold.dim_customer (
  customer_key BIGINT IDENTITY(1,1), customer_id VARCHAR(10) NOT NULL, city VARCHAR(40),
  valid_from DATE NOT NULL, valid_to DATE NOT NULL, is_current BOOLEAN NOT NULL
) DISTSTYLE ALL SORTKEY (customer_id);                      -- small table: copy it to every node

CREATE TABLE gold.fact_parcel (
  parcel_id VARCHAR(12) NOT NULL, customer_key BIGINT, depot_id CHAR(3), booked_date DATE, price_gbp DECIMAL(10,2)
) DISTKEY (customer_key) SORTKEY (booked_date);             -- sort by the column people filter on

CREATE TABLE staging.customer (customer_id VARCHAR(10), city VARCHAR(40));
COPY staging.customer FROM 's3://YOUR-BUCKET/silver/customers/'
IAM_ROLE 'arn:aws:iam::123456789012:role/redshift-read-silver' FORMAT AS PARQUET;

BEGIN;                                                      -- both steps succeed or neither does
UPDATE gold.dim_customer d SET valid_to = DATE '2026-12-08', is_current = FALSE
FROM staging.customer s WHERE d.customer_id = s.customer_id AND d.is_current AND d.city <> s.city;
INSERT INTO gold.dim_customer (customer_id, city, valid_from, valid_to, is_current)
SELECT s.customer_id, s.city, DATE '2026-12-08', DATE '9999-12-31', TRUE
FROM staging.customer s LEFT JOIN gold.dim_customer d ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL;
COMMIT;
