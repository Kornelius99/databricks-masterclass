-- 1. What people ask and how it ends (weekly)
SELECT date_trunc('WEEK', asked_at) AS week, decision, category, count(*) AS questions
FROM workspace.sales_ai.ops_assistant_log GROUP BY ALL ORDER BY week DESC, questions DESC;

-- 2. The backlog for the semantic layer: questions we asked back about, most frequent first.
--    Each one is a missing synonym, metric or dimension.
SELECT lower(question) AS question, category, count(*) AS times, max(asked_at) AS last_asked
FROM workspace.sales_ai.ops_assistant_log
WHERE decision = 'clarify' GROUP BY ALL ORDER BY times DESC LIMIT 50;

-- 3. Security: refused questions by category and user (repeated injection attempts are worth a conversation)
SELECT user_name, category, count(*) AS refused, max(asked_at) AS last_time
FROM workspace.sales_ai.ops_assistant_log
WHERE decision = 'refuse' AND category IN ('injection', 'dml', 'pii') GROUP BY ALL ORDER BY refused DESC;

-- 4. Blocked plans or SQL: should be zero. Anything here means a planner produced something outside the model.
SELECT * FROM workspace.sales_ai.ops_assistant_log WHERE decision = 'error' ORDER BY asked_at DESC;

-- 5. Which metrics are used (keeps the certified set focused)
SELECT m.metric, count(*) AS questions
FROM workspace.sales_ai.ops_assistant_log
LATERAL VIEW explode(from_json(get_json_object(plan, '$.metrics'), 'array<string>')) m AS metric
WHERE decision = 'answer' GROUP BY m.metric ORDER BY questions DESC;

-- 6. Latency by planner (rules are milliseconds; an LLM planner adds a model call)
SELECT planner, percentile(latency_ms, 0.5) AS p50_ms, percentile(latency_ms, 0.95) AS p95_ms, count(*) AS n
FROM workspace.sales_ai.ops_assistant_log WHERE decision = 'answer' GROUP BY planner;
