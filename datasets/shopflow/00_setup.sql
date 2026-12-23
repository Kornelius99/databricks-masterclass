-- =====================================================================
-- SQL MASTERCLASS — 00_setup.sql
-- Builds the "ShopFlow" e-commerce practice database (PostgreSQL 13+).
-- Fully self-contained and deterministic: no CSV downloads needed.
--   psql -d shopflow -f 00_setup.sql
-- Free online alternative: https://www.db-fiddle.com (choose PostgreSQL)
-- =====================================================================

DROP SCHEMA IF EXISTS shop CASCADE;
CREATE SCHEMA shop;
SET search_path TO shop;
SELECT setseed(0.42);  -- makes random() repeatable

-- ---------- Dimension-like tables ----------
CREATE TABLE customers (
    customer_id   INT PRIMARY KEY,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    email         TEXT,
    country       TEXT,
    signup_date   DATE NOT NULL,
    segment       TEXT CHECK (segment IN ('consumer','business'))
);

CREATE TABLE products (
    product_id    INT PRIMARY KEY,
    product_name  TEXT NOT NULL,
    category      TEXT NOT NULL,
    unit_price    NUMERIC(10,2) NOT NULL CHECK (unit_price > 0),
    unit_cost     NUMERIC(10,2) NOT NULL
);

-- ---------- Fact-like tables ----------
CREATE TABLE orders (
    order_id      INT PRIMARY KEY,
    customer_id   INT NOT NULL REFERENCES customers(customer_id),
    order_ts      TIMESTAMP NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('completed','cancelled','returned','pending')),
    channel       TEXT          -- web / mobile / store, sometimes NULL on purpose
);

CREATE TABLE order_items (
    order_id      INT REFERENCES orders(order_id),
    line_no       INT,
    product_id    INT REFERENCES products(product_id),
    quantity      INT NOT NULL CHECK (quantity > 0),
    discount_pct  NUMERIC(4,2) DEFAULT 0,
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE web_events (
    event_id      BIGINT PRIMARY KEY,
    customer_id   INT,          -- NULL = anonymous visitor
    event_ts      TIMESTAMP NOT NULL,
    event_type    TEXT NOT NULL -- page_view, add_to_cart, checkout, purchase
);

-- Raw "landing" table with messy data for the data-cleaning module
CREATE TABLE raw_customer_import (
    raw_id        SERIAL PRIMARY KEY,
    full_name     TEXT,
    email         TEXT,
    country       TEXT,
    signup_date   TEXT,   -- stored as text, mixed formats!
    loaded_at     TIMESTAMP DEFAULT now()
);

-- ---------- Data generation ----------
INSERT INTO customers
SELECT g,
       (ARRAY['Ava','Liam','Maya','Noah','Zara','Arjun','Chen','Sofia','Omar','Ines','Kofi','Yuki'])[1 + (g % 12)],
       (ARRAY['Patel','Smith','Garcia','Kim','Nguyen','Okafor','Rossi','Müller','Silva','Khan'])[1 + (g * 7 % 10)],
       CASE WHEN g % 17 = 0 THEN NULL ELSE 'user' || g || '@example.com' END,
       (ARRAY['India','USA','UK','Germany','Brazil','Nigeria','Japan','Canada'])[1 + (g * 3 % 8)],
       DATE '2023-01-01' + (g * 37 % 700),
       CASE WHEN g % 5 = 0 THEN 'business' ELSE 'consumer' END
FROM generate_series(1, 500) g;

INSERT INTO products VALUES
 (1,'Wireless Mouse','Electronics',25.00,11.00),
 (2,'Mechanical Keyboard','Electronics',89.00,45.00),
 (3,'27" Monitor','Electronics',279.00,190.00),
 (4,'USB-C Hub','Electronics',39.00,14.00),
 (5,'Noise-Cancel Headphones','Electronics',199.00,120.00),
 (6,'Desk Lamp','Home',34.00,12.00),
 (7,'Ergonomic Chair','Home',349.00,210.00),
 (8,'Standing Desk','Home',499.00,320.00),
 (9,'Coffee Beans 1kg','Grocery',22.00,9.00),
 (10,'Green Tea Box','Grocery',12.00,4.00),
 (11,'SQL Pocket Guide','Books',29.00,8.00),
 (12,'Data Engineering Book','Books',55.00,18.00),
 (13,'Statistics Book','Books',48.00,15.00),
 (14,'Water Bottle','Sports',18.00,5.00),
 (15,'Yoga Mat','Sports',42.00,16.00);

INSERT INTO orders
SELECT o,
       1 + floor(random() * 500)::int,
       TIMESTAMP '2024-01-01' + (random() * 700) * INTERVAL '1 day',
       CASE WHEN random() < 0.82 THEN 'completed'
            WHEN random() < 0.5  THEN 'cancelled'
            WHEN random() < 0.6  THEN 'returned'
            ELSE 'pending' END,
       CASE WHEN random() < 0.05 THEN NULL
            ELSE (ARRAY['web','mobile','store'])[1 + floor(random()*3)::int] END
FROM generate_series(1, 5000) o;

INSERT INTO order_items
SELECT o.order_id, l,
       1 + floor(random() * 15)::int,
       1 + floor(random() * 3)::int,
       CASE WHEN random() < 0.2 THEN 0.10 ELSE 0 END
FROM orders o
CROSS JOIN LATERAL generate_series(1, 1 + ((o.order_id * 7 + o.customer_id) % 3)) l;

INSERT INTO web_events
-- 4,000 sessions x 5 events; events inside a session are minutes apart,
-- later steps of the funnel become progressively rarer.
SELECT e,
       CASE WHEN sess % 4 = 0 THEN NULL ELSE 1 + (sess * 13 % 500) END,
       TIMESTAMP '2024-06-01' + (sess * 7919 % 129600) * INTERVAL '1 minute'
                              + pos * (1 + floor(random() * 8)) * INTERVAL '1 minute',
       CASE WHEN pos <= 1 THEN 'page_view'
            WHEN pos = 2 AND r < 0.45 THEN 'add_to_cart'
            WHEN pos = 3 AND r < 0.25 THEN 'checkout'
            WHEN pos = 4 AND r < 0.15 THEN 'purchase'
            ELSE 'page_view' END
FROM (SELECT g AS e, (g - 1) / 5 AS sess, (g - 1) % 5 AS pos,
             (((g - 1) / 5) * 2654435761 % 1000) / 1000.0 AS r   -- same r for whole session
      FROM generate_series(1, 20000) g) s;

INSERT INTO raw_customer_import (full_name, email, country, signup_date) VALUES
 ('  ava patel ', 'AVA.PATEL@Example.com ', 'india', '2024-03-05'),
 ('Ava Patel',    'ava.patel@example.com',  'India', '05/03/2024'),
 ('LIAM SMITH',   NULL,                     'U.S.A', '2024/04/11'),
 ('Maya  Garcia', 'maya@example',           'usa',   '2024-13-01'),
 ('Noah Kim',     'noah.kim@example.com',   ' UK',   ''),
 ('Zara Nguyen',  'zara.nguyen@example.com','United Kingdom', '2024-07-19'),
 ('Zara Nguyen',  'zara.nguyen@example.com','United Kingdom', '2024-07-19');

-- Semi-structured data for the JSON module: one JSON payload per purchase event
CREATE TABLE event_payloads AS
SELECT e.event_id,
       e.customer_id,
       e.event_ts,
       jsonb_build_object(
         'device',   jsonb_build_object('os', (ARRAY['iOS','Android','Windows','macOS'])[1 + (e.event_id % 4)],
                                        'app_version', '3.' || (e.event_id % 7)),
         'utm',      CASE WHEN e.event_id % 3 = 0 THEN NULL
                          ELSE jsonb_build_object('source', (ARRAY['google','newsletter','instagram'])[1 + (e.event_id % 3)],
                                                  'campaign', 'bf' || (2024 + e.event_id % 2)) END,
         'items',    (SELECT jsonb_agg(jsonb_build_object('sku', 1 + ((e.event_id / 5 * 7 + k * 4) % 15), 'qty', 1 + ((e.event_id / 5 + k) % 2)))
                      FROM generate_series(1, 1 + (e.event_id / 5 % 3)) k)
       ) || CASE WHEN (e.event_id / 5) % 5 = 0 THEN '{"coupon": "SAVE10"}'::jsonb ELSE '{}'::jsonb END
         AS payload
FROM web_events e
WHERE e.event_type = 'purchase';
ALTER TABLE event_payloads ADD PRIMARY KEY (event_id);

-- ---------- Modeled objects used throughout the video ----------
-- order_facts: one row per COMPLETED order with its value (Module 5)
CREATE OR REPLACE VIEW order_facts AS
SELECT o.order_id, o.customer_id, o.order_ts, o.channel,
       round(sum(oi.quantity * p.unit_price * (1 - oi.discount_pct)), 2) AS order_value
FROM orders o
JOIN order_items oi USING (order_id)
JOIN products p USING (product_id)
WHERE o.status = 'completed'
GROUP BY o.order_id, o.customer_id, o.order_ts, o.channel;

-- Star schema + SCD Type 2 customer dimension (Module 8)
DROP TABLE IF EXISTS fct_sales, dim_date, dim_customer CASCADE;

CREATE TABLE dim_date AS
SELECT d::date                         AS date_key,
       extract(year FROM d)::int       AS year,
       extract(quarter FROM d)::int    AS quarter,
       extract(month FROM d)::int      AS month,
       to_char(d, 'Day')               AS day_name,
       extract(isodow FROM d) IN (6,7) AS is_weekend
FROM generate_series(DATE '2024-01-01', DATE '2025-12-31', INTERVAL '1 day') d;
ALTER TABLE dim_date ADD PRIMARY KEY (date_key);

CREATE TABLE fct_sales AS               -- grain: one row per order line
SELECT oi.order_id, oi.line_no, o.customer_id, oi.product_id,
       o.order_ts::date AS date_key, o.channel, oi.quantity,
       round(oi.quantity * p.unit_price * (1 - oi.discount_pct), 2) AS net_revenue,
       round(oi.quantity * p.unit_cost, 2)                          AS cost
FROM order_items oi
JOIN orders o USING (order_id)
JOIN products p USING (product_id)
WHERE o.status = 'completed';
ALTER TABLE fct_sales ADD PRIMARY KEY (order_id, line_no);

-- Typical BI query on a star schema
SELECT d.year, d.quarter, p.category, sum(f.net_revenue - f.cost) AS gross_profit
FROM fct_sales f
JOIN dim_date d USING (date_key)
JOIN products p USING (product_id)
GROUP BY 1, 2, 3 ORDER BY 1, 2, 4 DESC LIMIT 6;

-- 8.2 DML basics: INSERT / UPDATE / DELETE  (wrap experiments in a transaction!)
BEGIN;
UPDATE products SET unit_price = unit_price * 1.10 WHERE category = 'Books';
SELECT product_name, unit_price FROM products WHERE category = 'Books';
ROLLBACK;   -- nothing was changed

-- 8.3 SCD Type 2 dimension (keeps history of changes)
CREATE TABLE dim_customer (
    customer_sk  SERIAL PRIMARY KEY,           -- surrogate key
    customer_id  INT NOT NULL,                 -- natural/business key
    country      TEXT,
    segment      TEXT,
    valid_from   DATE NOT NULL,
    valid_to     DATE,                         -- NULL = current
    is_current   BOOLEAN NOT NULL DEFAULT true
);
INSERT INTO dim_customer (customer_id, country, segment, valid_from)
SELECT customer_id, country, segment, signup_date FROM customers;

-- Incoming change batch: customer 1 moved country, customer 2 became business
CREATE TEMP TABLE stg_customer_changes AS
SELECT 1 AS customer_id, 'Canada' AS country, 'consumer' AS segment, DATE '2025-06-01' AS change_date
UNION ALL SELECT 2, (SELECT country FROM customers WHERE customer_id = 2), 'business', DATE '2025-06-01';

BEGIN;
-- (a) close the old versions that changed
UPDATE dim_customer d
SET valid_to = s.change_date - 1, is_current = false
FROM stg_customer_changes s
WHERE d.customer_id = s.customer_id AND d.is_current
  AND (d.country, d.segment) IS DISTINCT FROM (s.country, s.segment);
-- (b) insert the new current versions
INSERT INTO dim_customer (customer_id, country, segment, valid_from)
SELECT s.customer_id, s.country, s.segment, s.change_date
FROM stg_customer_changes s
WHERE NOT EXISTS (SELECT 1 FROM dim_customer d
                  WHERE d.customer_id = s.customer_id AND d.is_current);
COMMIT;


ANALYZE;
SELECT 'customers' t, count(*) FROM customers UNION ALL
SELECT 'products', count(*) FROM products UNION ALL
SELECT 'orders', count(*) FROM orders UNION ALL
SELECT 'order_items', count(*) FROM order_items UNION ALL
SELECT 'web_events', count(*) FROM web_events;
