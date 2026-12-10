-- P01: SQL foundations for data engineers
-- Run this first: creates the two tables and loads the sample data.

DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS sales_orders;

-- Create the employees table
CREATE TABLE employees (
  employee_id   INT,
  employee_name STRING,
  team          STRING,
  country       STRING,
  base_salary   INT
);
INSERT INTO employees VALUES
  (101, 'Aisha', 'Mobile',    'UK',        32000),
  (102, 'Diego', 'Broadband', 'Spain',     29000),
  (103, 'Mei',   'Mobile',    'Singapore', 41000),
  (104, 'Tom',   'Broadband', 'USA',       36000),
  (105, 'Priya', 'Mobile',    'India',     27000);

-- Create the sales_orders table
CREATE TABLE sales_orders (
  order_id INT, employee_id INT, campaign STRING,
  product STRING, order_date DATE, amount DECIMAL(10,2)
);
INSERT INTO sales_orders VALUES
  (1001, 101, 'Mobile',    'SIM only',  DATE'2026-11-03', 500.00),
  (1002, 101, 'Mobile',    'Handset',   DATE'2026-11-05', 700.00),
  (1003, 102, 'Broadband', 'Fibre 500', DATE'2026-11-05', 800.00),
  (1004, 103, 'Mobile',    'Handset',   DATE'2026-11-06', 600.00),
  (1005, 103, 'Mobile',    'Handset',   DATE'2026-11-10', 900.00),
  (1006, 103, 'Mobile',    'SIM only',  DATE'2026-11-12', 450.00),
  (1007, 104, 'Broadband', 'Fibre 900', DATE'2026-11-12', 750.00),
  (1008, 104, 'Broadband', 'Fibre 500', DATE'2026-11-14', 850.00),
  (1009, 999, 'Mobile',    'SIM only',  DATE'2026-11-15', 300.00),
  (1010, 102, 'Broadband', 'Fibre 900', DATE'2026-11-16', NULL);
