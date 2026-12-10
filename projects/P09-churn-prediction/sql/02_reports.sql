-- 1. This month's call list for the retention team
SELECT risk_rank, customer_id, round(churn_probability * 100, 1) AS churn_pct, expected_value, plan, contract,
       tickets_30d, usage_trend
FROM workspace.churn.gold_churn_scores
WHERE as_of = date_trunc('MONTH', current_date()) AND call
ORDER BY expected_value DESC;

-- 2. Did last month's calls go to the right people? (needs labels: 30 days later)
SELECT s.as_of, count(*) AS called, sum(l.churned_30d) AS would_have_left,
       round(avg(l.churned_30d), 3) AS precision_called,
       round((SELECT avg(churned_30d) FROM workspace.churn.labels_churn_30d x WHERE x.as_of = s.as_of), 3) AS base_rate
FROM workspace.churn.gold_churn_scores s
JOIN workspace.churn.labels_churn_30d l USING (customer_id, as_of)
WHERE s.call
GROUP BY s.as_of ORDER BY s.as_of DESC;

-- 3. Lift by risk decile (is the ranking still good?)
SELECT s.as_of, ntile(10) OVER (PARTITION BY s.as_of ORDER BY s.churn_probability DESC) AS decile, l.churned_30d
FROM workspace.churn.gold_churn_scores s JOIN workspace.churn.labels_churn_30d l USING (customer_id, as_of);

-- 4. Features drifting away from the training data
SELECT as_of, feature, psi, status FROM workspace.churn.ops_feature_drift
WHERE status <> 'ok' ORDER BY as_of DESC, psi DESC;

-- 5. Monthly churn rate and how many customers are scored
SELECT as_of, count(*) AS customers, round(avg(churned_30d), 4) AS churn_rate
FROM workspace.churn.labels_churn_30d GROUP BY as_of ORDER BY as_of;

-- 6. Which model version produced each month's scores (audit: every score traces to a registered version)
SELECT as_of, model_version, count(*) AS customers, min(scored_at) AS scored_at
FROM workspace.churn.gold_churn_scores GROUP BY ALL ORDER BY as_of DESC;
