-- Dashboard queries (Databricks SQL). Locally the same tables are Delta folders under lakehouse/.

-- 1. Revenue trend: one line per day
SELECT sale_date, SUM(revenue) AS revenue, SUM(orders) AS orders
FROM retail.gold_daily_sales
GROUP BY sale_date
ORDER BY sale_date;

-- 2. Revenue by category (bar chart)
SELECT category, SUM(revenue) AS revenue, ROUND(100 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS pct_of_total
FROM retail.gold_daily_sales
GROUP BY category
ORDER BY revenue DESC;

-- 3. Store league table with average basket
SELECT store_name, country, SUM(orders) AS orders, SUM(revenue) AS revenue,
       ROUND(SUM(revenue) / SUM(orders), 2) AS avg_order_value,
       RANK() OVER (ORDER BY SUM(revenue) DESC) AS rank
FROM retail.gold_daily_sales
GROUP BY store_name, country
ORDER BY rank;
