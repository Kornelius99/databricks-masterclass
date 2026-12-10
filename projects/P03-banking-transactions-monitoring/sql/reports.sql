-- 1. Operations morning check: did yesterday reconcile?
SELECT balance_date,
       count_if(status = 'matched')  AS matched,
       count_if(status <> 'matched') AS breaks,
       sum(abs(difference)) FILTER (WHERE status <> 'matched') AS break_value
FROM workspace.banking.gold_recon
GROUP BY balance_date
ORDER BY balance_date DESC;

-- 2. Open breaks with the first day each one appeared (where to start looking)
SELECT account_id, min(balance_date) AS first_break_date, max(difference) AS difference, count(*) AS days_open
FROM workspace.banking.gold_recon
WHERE status <> 'matched'
GROUP BY account_id
ORDER BY first_break_date;

-- 3. Compliance work queue: open alerts, oldest first
SELECT a.rule_id, a.account_id, a.txn_id, a.txn_ts, a.amount, a.details, a.raised_at
FROM workspace.banking.gold_alerts a
WHERE a.status = 'open'
ORDER BY a.raised_at, a.txn_ts;

-- 4. Alerts per rule and outcome (how noisy is each rule?)
SELECT rule_id, status, count(*) AS alerts
FROM workspace.banking.gold_alerts
GROUP BY rule_id, status
ORDER BY rule_id, status;

-- 5. Daily balance trend for one account
SELECT balance_date, txn_count, net_amount, closing_balance
FROM workspace.banking.gold_daily_balances
WHERE account_id = 'ACC0014'
ORDER BY balance_date;

-- 6. Feed quality: rejected rows and late rows per file
SELECT q._source_file, q.reject_reason, count(*) AS rows
FROM workspace.banking.silver_quarantine q
GROUP BY ALL ORDER BY 1, 2;

SELECT _source_file, count_if(late_days > 0) AS late_rows, max(late_days) AS max_days_late
FROM workspace.banking.silver_transactions
GROUP BY _source_file ORDER BY 1;
