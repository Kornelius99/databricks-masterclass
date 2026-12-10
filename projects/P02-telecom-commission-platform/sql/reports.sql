-- 1. Monthly commission statement per agent (what payroll receives)
SELECT month, agent_id, agent_name, team_at_sale, orders, sales_value, commission
FROM telecom.gold_commission_monthly
ORDER BY month, commission DESC;

-- 2. Commission by rule and campaign: what each rule cost the business
SELECT rule_id, campaign, COUNT(*) AS orders, SUM(commission) AS commission
FROM telecom.fact_commission
GROUP BY rule_id, campaign
ORDER BY rule_id;

-- 3. An agent's history: which team they were in, and when (SCD Type 2)
SELECT agent_id, agent_name, team, valid_from, valid_to, is_current
FROM telecom.dim_agent
WHERE agent_id = 'A004'
ORDER BY valid_from;
