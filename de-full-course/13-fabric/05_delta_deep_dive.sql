-- Microsoft Fabric · Module 5: Delta Lake in Fabric: SCD Type 2, schema evolution, OPTIMIZE, VACUUM and RESTORE
-- The code from the video, in the order it is shown.

-- ---- The history
SELECT customer_id, city, email, valid_from, valid_to, is_current
FROM dim_customer
ORDER BY customer_id, valid_from;

