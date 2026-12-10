-- P01: SQL foundations for data engineers
-- Every query from the video, in the same order. Run 01_setup.sql first.

-- Your first query: SELECT *
SELECT * FROM employees;

-- Pick only the columns you need
SELECT employee_name, team
FROM employees;

-- Filter rows with WHERE
SELECT employee_name, team, base_salary
FROM employees
WHERE team = 'Mobile';

-- Combine conditions: AND, OR
SELECT employee_name, team, base_salary
FROM employees
WHERE team = 'Mobile'
  AND base_salary > 30000;

-- IN and BETWEEN
SELECT order_id, product, order_date, amount
FROM sales_orders
WHERE product IN ('Handset', 'Fibre 900')
  AND order_date BETWEEN DATE'2026-11-01' AND DATE'2026-11-12';

-- The NULL trap: = NULL
SELECT order_id, amount
FROM sales_orders
WHERE amount = NULL;

-- The fix: IS NULL
SELECT order_id, employee_id, amount
FROM sales_orders
WHERE amount IS NULL;

-- Sort with ORDER BY, cut with LIMIT
SELECT order_id, amount
FROM sales_orders
ORDER BY amount DESC
LIMIT 4;

-- Aggregates: one row that summarises many
SELECT COUNT(*)              AS all_rows,
       COUNT(amount)         AS with_amount,
       SUM(amount)           AS total,
       ROUND(AVG(amount), 2) AS avg_amount,
       MIN(amount)           AS smallest,
       MAX(amount)           AS largest
FROM sales_orders;

-- GROUP BY: one summary per group
SELECT campaign,
       COUNT(*)    AS orders,
       SUM(amount) AS revenue
FROM sales_orders
GROUP BY campaign;

-- HAVING: filter the groups
SELECT employee_id,
       COUNT(*) AS orders
FROM sales_orders
GROUP BY employee_id
HAVING COUNT(*) > 2;

-- Proof: an alias doesn't exist yet in WHERE
-- This query FAILS ON PURPOSE (it's commented out so 'run all' keeps going). Uncomment it to see the error.
-- SELECT order_id, amount * 0.10 AS bonus
-- FROM sales_orders
-- WHERE bonus > 50;

-- INNER JOIN
SELECT e.employee_name, o.order_id, o.amount
FROM sales_orders o
INNER JOIN employees e
  ON o.employee_id = e.employee_id
ORDER BY o.order_id;

-- LEFT JOIN: keep every employee
SELECT e.employee_name, o.order_id, o.amount
FROM employees e
LEFT JOIN sales_orders o
  ON e.employee_id = o.employee_id
ORDER BY e.employee_name, o.order_id;

-- Who has sold nothing? (anti-join)
SELECT e.employee_id, e.employee_name
FROM employees e
LEFT JOIN sales_orders o
  ON e.employee_id = o.employee_id
WHERE o.order_id IS NULL;

-- Data check: orders with no employee
SELECT o.order_id, o.employee_id, o.amount
FROM sales_orders o
LEFT JOIN employees e
  ON o.employee_id = e.employee_id
WHERE e.employee_id IS NULL;

-- The report management asked for
SELECT e.employee_name,
       COUNT(o.amount)               AS orders,
       COALESCE(SUM(o.amount), 0)    AS revenue,
       COUNT(o.amount) * 8.50        AS commission
FROM employees e
LEFT JOIN sales_orders o
  ON e.employee_id = o.employee_id
GROUP BY e.employee_name
ORDER BY revenue DESC;

-- Reconcile: does the report add up?
SELECT
  (SELECT SUM(amount) FROM sales_orders) AS source_total,
  (SELECT SUM(o.amount)
     FROM sales_orders o
     JOIN employees e ON o.employee_id = e.employee_id) AS report_total;
