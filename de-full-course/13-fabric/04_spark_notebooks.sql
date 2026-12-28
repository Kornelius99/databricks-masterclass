-- Microsoft Fabric · Module 4: Spark notebooks in Fabric: bronze to silver with PySpark, quarantine and MERGE
-- The code from the video, in the order it is shown.

-- ---- Silver: the result
SELECT order_id, customer_id, product_id, quantity, order_ts
FROM lh_silver.orders
ORDER BY order_id;

