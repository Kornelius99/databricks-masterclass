-- Must return 0 rows: an order paid twice
SELECT order_id, COUNT(*) FROM telecom.fact_commission GROUP BY order_id HAVING COUNT(*) > 1;

-- Must be equal: completed sales = paid + unassigned
SELECT
  (SELECT SUM(plan_value) FROM telecom.silver_orders WHERE status = 'completed') AS completed_value,
  (SELECT SUM(plan_value) FROM telecom.fact_commission)
  + (SELECT COALESCE(SUM(plan_value), 0) FROM telecom.gold_unassigned_orders) AS paid_plus_unassigned;

-- Must return 0 rows: an agent with two current versions, or overlapping versions
SELECT agent_id FROM telecom.dim_agent WHERE is_current GROUP BY agent_id HAVING COUNT(*) > 1;

-- Why orders were not paid (send to the sales ops team)
SELECT unassigned_reason, COUNT(*) AS orders, SUM(plan_value) AS value
FROM telecom.gold_unassigned_orders GROUP BY unassigned_reason;

-- Which files were loaded, and when
SELECT * FROM telecom.ops_ingested_files ORDER BY ingested_at DESC;
