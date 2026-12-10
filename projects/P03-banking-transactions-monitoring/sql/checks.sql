-- Each query must return ZERO rows. Run after every load (or as a SQL alert).

-- 1. A transaction is never stored twice
SELECT txn_id, count(*) FROM workspace.banking.silver_transactions GROUP BY txn_id HAVING count(*) > 1;

-- 2. Every account has exactly one balance per day
SELECT account_id, balance_date, count(*) FROM workspace.banking.gold_daily_balances
GROUP BY ALL HAVING count(*) > 1;

-- 3. Balance = opening + all movements up to that day
WITH m AS (
  SELECT b.account_id, b.balance_date, b.closing_balance,
         a.opening_balance + sum(b.net_amount) OVER (PARTITION BY b.account_id ORDER BY b.balance_date) AS expected
  FROM workspace.banking.gold_daily_balances b JOIN workspace.banking.silver_accounts a USING (account_id))
SELECT * FROM m WHERE closing_balance <> expected;

-- 4. Nothing in silver for an account we don't know
SELECT t.* FROM workspace.banking.silver_transactions t
LEFT ANTI JOIN workspace.banking.silver_accounts a USING (account_id);

-- 5. An alert never points at a transaction that isn't in silver
SELECT a.* FROM workspace.banking.gold_alerts a
LEFT ANTI JOIN workspace.banking.silver_transactions t USING (txn_id);
