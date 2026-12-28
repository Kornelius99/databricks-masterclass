-- Microsoft Fabric · Module 7: Real-Time Intelligence: Eventstream, Eventhouse, KQL and Spark Structured Streaming
-- The code from the video, in the order it is shown.

-- ---- Gold: clicks per minute, late event included
SELECT date_trunc('minute', event_ts) AS minute,
       count(*)                          AS clicks,
       count_if(page = '/cart')          AS cart_views,
       count_if(page = '/checkout')      AS checkouts
FROM clicks
GROUP BY 1
ORDER BY 1;

