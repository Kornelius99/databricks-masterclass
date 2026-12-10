# Databricks notebook source
# MAGIC %md
# MAGIC # P01: SQL foundations for data engineers
# MAGIC Import into Databricks (Workspace > Import) and run top to bottom on serverless compute.

# COMMAND ----------

# MAGIC %md
# MAGIC ### Create the employees table

# COMMAND ----------

# MAGIC %sql
# MAGIC DROP TABLE IF EXISTS employees

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE TABLE employees (
# MAGIC   employee_id   INT,
# MAGIC   employee_name STRING,
# MAGIC   team          STRING,
# MAGIC   country       STRING,
# MAGIC   base_salary   INT
# MAGIC )

# COMMAND ----------

# MAGIC %sql
# MAGIC INSERT INTO employees VALUES
# MAGIC   (101, 'Aisha', 'Mobile',    'UK',        32000),
# MAGIC   (102, 'Diego', 'Broadband', 'Spain',     29000),
# MAGIC   (103, 'Mei',   'Mobile',    'Singapore', 41000),
# MAGIC   (104, 'Tom',   'Broadband', 'USA',       36000),
# MAGIC   (105, 'Priya', 'Mobile',    'India',     27000)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Create the sales_orders table

# COMMAND ----------

# MAGIC %sql
# MAGIC DROP TABLE IF EXISTS sales_orders

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE TABLE sales_orders (
# MAGIC   order_id INT, employee_id INT, campaign STRING,
# MAGIC   product STRING, order_date DATE, amount DECIMAL(10,2)
# MAGIC )

# COMMAND ----------

# MAGIC %sql
# MAGIC INSERT INTO sales_orders VALUES
# MAGIC   (1001, 101, 'Mobile',    'SIM only',  DATE'2026-11-03', 500.00),
# MAGIC   (1002, 101, 'Mobile',    'Handset',   DATE'2026-11-05', 700.00),
# MAGIC   (1003, 102, 'Broadband', 'Fibre 500', DATE'2026-11-05', 800.00),
# MAGIC   (1004, 103, 'Mobile',    'Handset',   DATE'2026-11-06', 600.00),
# MAGIC   (1005, 103, 'Mobile',    'Handset',   DATE'2026-11-10', 900.00),
# MAGIC   (1006, 103, 'Mobile',    'SIM only',  DATE'2026-11-12', 450.00),
# MAGIC   (1007, 104, 'Broadband', 'Fibre 900', DATE'2026-11-12', 750.00),
# MAGIC   (1008, 104, 'Broadband', 'Fibre 500', DATE'2026-11-14', 850.00),
# MAGIC   (1009, 999, 'Mobile',    'SIM only',  DATE'2026-11-15', 300.00),
# MAGIC   (1010, 102, 'Broadband', 'Fibre 900', DATE'2026-11-16', NULL)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Your first query: SELECT *

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM employees

# COMMAND ----------

# MAGIC %md
# MAGIC ### Pick only the columns you need

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT employee_name, team
# MAGIC FROM employees

# COMMAND ----------

# MAGIC %md
# MAGIC ### Filter rows with WHERE

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT employee_name, team, base_salary
# MAGIC FROM employees
# MAGIC WHERE team = 'Mobile'

# COMMAND ----------

# MAGIC %md
# MAGIC ### Combine conditions: AND, OR

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT employee_name, team, base_salary
# MAGIC FROM employees
# MAGIC WHERE team = 'Mobile'
# MAGIC   AND base_salary > 30000

# COMMAND ----------

# MAGIC %md
# MAGIC ### IN and BETWEEN

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT order_id, product, order_date, amount
# MAGIC FROM sales_orders
# MAGIC WHERE product IN ('Handset', 'Fibre 900')
# MAGIC   AND order_date BETWEEN DATE'2026-11-01' AND DATE'2026-11-12'

# COMMAND ----------

# MAGIC %md
# MAGIC ### The NULL trap: = NULL

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT order_id, amount
# MAGIC FROM sales_orders
# MAGIC WHERE amount = NULL

# COMMAND ----------

# MAGIC %md
# MAGIC ### The fix: IS NULL

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT order_id, employee_id, amount
# MAGIC FROM sales_orders
# MAGIC WHERE amount IS NULL

# COMMAND ----------

# MAGIC %md
# MAGIC ### Sort with ORDER BY, cut with LIMIT

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT order_id, amount
# MAGIC FROM sales_orders
# MAGIC ORDER BY amount DESC
# MAGIC LIMIT 4

# COMMAND ----------

# MAGIC %md
# MAGIC ### Aggregates: one row that summarises many

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT COUNT(*)              AS all_rows,
# MAGIC        COUNT(amount)         AS with_amount,
# MAGIC        SUM(amount)           AS total,
# MAGIC        ROUND(AVG(amount), 2) AS avg_amount,
# MAGIC        MIN(amount)           AS smallest,
# MAGIC        MAX(amount)           AS largest
# MAGIC FROM sales_orders

# COMMAND ----------

# MAGIC %md
# MAGIC ### GROUP BY: one summary per group

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT campaign,
# MAGIC        COUNT(*)    AS orders,
# MAGIC        SUM(amount) AS revenue
# MAGIC FROM sales_orders
# MAGIC GROUP BY campaign

# COMMAND ----------

# MAGIC %md
# MAGIC ### HAVING: filter the groups

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT employee_id,
# MAGIC        COUNT(*) AS orders
# MAGIC FROM sales_orders
# MAGIC GROUP BY employee_id
# MAGIC HAVING COUNT(*) > 2

# COMMAND ----------

# MAGIC %md
# MAGIC ### Proof: an alias doesn't exist yet in WHERE

# COMMAND ----------

# MAGIC %md
# MAGIC This query **fails on purpose**. Copy it into a new cell to see the error:
# MAGIC ```sql
# MAGIC SELECT order_id, amount * 0.10 AS bonus
# MAGIC FROM sales_orders
# MAGIC WHERE bonus > 50
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ### INNER JOIN

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT e.employee_name, o.order_id, o.amount
# MAGIC FROM sales_orders o
# MAGIC INNER JOIN employees e
# MAGIC   ON o.employee_id = e.employee_id
# MAGIC ORDER BY o.order_id

# COMMAND ----------

# MAGIC %md
# MAGIC ### LEFT JOIN: keep every employee

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT e.employee_name, o.order_id, o.amount
# MAGIC FROM employees e
# MAGIC LEFT JOIN sales_orders o
# MAGIC   ON e.employee_id = o.employee_id
# MAGIC ORDER BY e.employee_name, o.order_id

# COMMAND ----------

# MAGIC %md
# MAGIC ### Who has sold nothing? (anti-join)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT e.employee_id, e.employee_name
# MAGIC FROM employees e
# MAGIC LEFT JOIN sales_orders o
# MAGIC   ON e.employee_id = o.employee_id
# MAGIC WHERE o.order_id IS NULL

# COMMAND ----------

# MAGIC %md
# MAGIC ### Data check: orders with no employee

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT o.order_id, o.employee_id, o.amount
# MAGIC FROM sales_orders o
# MAGIC LEFT JOIN employees e
# MAGIC   ON o.employee_id = e.employee_id
# MAGIC WHERE e.employee_id IS NULL

# COMMAND ----------

# MAGIC %md
# MAGIC ### The report management asked for

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT e.employee_name,
# MAGIC        COUNT(o.amount)               AS orders,
# MAGIC        COALESCE(SUM(o.amount), 0)    AS revenue,
# MAGIC        COUNT(o.amount) * 8.50        AS commission
# MAGIC FROM employees e
# MAGIC LEFT JOIN sales_orders o
# MAGIC   ON e.employee_id = o.employee_id
# MAGIC GROUP BY e.employee_name
# MAGIC ORDER BY revenue DESC

# COMMAND ----------

# MAGIC %md
# MAGIC ### Reconcile: does the report add up?

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   (SELECT SUM(amount) FROM sales_orders) AS source_total,
# MAGIC   (SELECT SUM(o.amount)
# MAGIC      FROM sales_orders o
# MAGIC      JOIN employees e ON o.employee_id = e.employee_id) AS report_total
