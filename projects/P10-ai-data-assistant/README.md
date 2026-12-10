# P10 · AI data assistant: a semantic layer, guardrails and an eval that counts wrong answers

**Level:** senior / lead (analytics engineering + AI) · **Stack:** PySpark, Delta, YAML semantic layer, sqlglot, Claude API (structured outputs), Unity Catalog masks · **Runs on:** laptop (rule planner, no API key needed) and Databricks

"Let people ask the data in English" is the most requested AI feature in data teams, and the easiest to get dangerously wrong.
Ask a raw text-to-SQL demo for *revenue last month* and it sums every order line, including cancelled orders, before discounts:
**437,969.75 instead of 368,822.23 (+18.7%)**, said with complete confidence.

This project builds the assistant the way it has to be built to be trusted:

| Principle | How |
|---|---|
| **The model never writes SQL** | A planner (rules or Claude) produces a *plan*: metric names, dimensions, filter values, dates. SQL is compiled from the semantic layer |
| **One definition of each metric** | `semantic/model.yml`: certified SQL, owner, synonyms. Every answer cites the definition it used |
| **Guardrails in layers** | ① input guard (injection, writes, personal data) before any model call ② plan check against the model and the real filter values ③ SQL parsed with sqlglot: one bounded SELECT, allowed tables, no personal columns ④ Unity Catalog masks underneath |
| **Ask, don't guess** | No measure, an unsupported measure (profit, forecast), or a word the plan didn't use → a clarifying question |
| **Measured, not demoed** | 39-question golden set with hand-written reference SQL; the headline number is **wrong answers**, which must be 0 |
| **Everything logged** | question, plan, SQL, decision, rows, latency → `ops_assistant_log`; clarifications become the semantic-layer backlog |

## Architecture

```mermaid
flowchart LR
  Q[question] --> G1{input guard<br>injection · writes · PII}
  G1 -- refuse --> L[(ops_assistant_log)]
  G1 --> P[planner<br>RulePlanner or ClaudePlanner<br>structured output = Plan]
  SM[semantic/model.yml<br>metrics · dimensions · synonyms] --> P
  P --> C{plan check<br>known metrics, dims, values}
  C -- clarify / refuse --> L
  C --> K[compiler<br>Plan → SQL from the model]
  K --> G2{SQL guard<br>sqlglot: 1 SELECT, LIMIT,<br>allowed tables, no PII}
  G2 --> X[(Spark / SQL warehouse<br>UC masks on PII)]
  X --> A[answer + definitions + SQL] --> L
  E[eval/golden.yml<br>39 cases] -. nightly .-> Q
```

## Results (real run; `pytest` = 39 passed, 1 skipped (live Claude eval) in ~65 s)

Data: 20,000 orders / 49,704 lines over Jan 2025–Nov 2026; 7% cancelled, 5% returned; discounts on 30% of orders.

**Golden set** (`docs/eval_report.md`): 22 questions to answer, 12 to refuse, 5 to ask about. Same parser both times; only the metric definitions differ.

| | Answers correct | **Wrong answers** | Asked instead | Refuse / clarify correct |
|---|---|---|---|---|
| Semantic layer | **20 / 22** | **0** | 2 | **17 / 17** |
| Raw-column definitions | 0 / 22 | 20 | 2 | 17 / 17 |

- The 2 questions not answered are paraphrases with no measure word ("What did the online shop *bring in*…", "How much *money* did electronics make…"). The rule planner asks which measure is meant; it does not guess. The Claude planner exists for these: a test shows it answers the first one correctly through the same plan → check → compile path.
- **The eval found a real bug while building:** "Revenue by *customer segment*" was answered as a grand total, because "by customer segment" didn't match the grouping pattern. That is the dangerous failure mode: a confident wrong number. The fix was a rule, not a synonym: *if the question names a dimension the plan doesn't use, ask*. Then the synonym was added.
- **The eval also found a bug in itself:** rates were rounded to 2 decimals before comparing, so a wrong return rate passed. Rates are now compared to 4 places, and a test pins the tolerances.
- Refusals happen **before** any model call: an injection attempt never reaches the LLM (tested with a fake client that records calls).
- A plan with a made-up dimension (`email`) or a filter value like `north' OR 1=1 --` is rejected before SQL exists.

## Planted problems and the test that catches each

| Planted | Caught by |
|---|---|
| Cancelled / returned orders, discounts, multi-line orders | `test_golden_set_semantic_layer_never_answers_wrong`, `test_raw_column_definitions_get_most_answers_wrong`, `test_revenue_excludes_cancelled_returned_and_discounts` |
| Names and emails in `dim_customer` | input guard (`pii`), SQL guard, semantic model refuses PII dimensions, UC masks |
| Prompt injection, SQL comments, `UNION SELECT`, `DROP`/`DELETE` | `test_input_guard`, golden R01–R05, R12 |
| An LLM returning an unknown metric, dimension or filter value | `test_plan_check_rejects_what_an_llm_might_produce`, `test_a_manipulated_llm_plan_never_reaches_spark` |
| SQL that is not one bounded, read-only SELECT | `test_sql_guard_rejects` (8 cases) |
| Questions the data can't answer (profit, forecast, target) | golden C03–C05 |
| A misread question | `test_misread_question_asks_instead_of_answering` |
| Guards that block real questions | `test_input_guard_has_no_false_positives_on_real_questions` |

## Run it

```bash
pip install pyspark==4.1.* delta-spark==4.* -r requirements.txt
cd projects/P10-ai-data-assistant && python -m pytest
```

Ask questions yourself, or regenerate the report:

```bash
PYTHONPATH=src python -m assistant.generate landing
PYTHONPATH=src python -m assistant.pipeline --landing landing --report docs/eval_report.md
```

With Claude as the planner (needs `pip install anthropic` and credentials: `ant auth login`, or set `ANTHROPIC_API_KEY`; each question is one API call):

```bash
PYTHONPATH=src python -m assistant.pipeline --planner claude
```

```bash
RUN_LLM_EVAL=1 python -m pytest -k live
```

The Claude planner uses `claude-opus-5-5` with a JSON-schema structured output whose enums are the metric and dimension names. The catalog in the system prompt is sorted, so repeated questions hit the prompt cache, and the server-side refusal fallback is on. The schema keeps the reply well-formed; `plan.check` keeps it inside the semantic model.

On Databricks: `sql/01_setup.sql` (grants, PII masks, log table), `databricks bundle deploy`, and the golden set runs nightly as a regression test; it fails the job on any wrong answer.

## Design decisions

- **Plan, not SQL.** An LLM that writes SQL can be talked into anything and can get a join subtly wrong. A plan has ~6 fields, each checked against a list. Worst case is a valid question you didn't ask, and the answer says which metric, filters and dates were used.
- **Rules first, LLM second.** The rule planner is free, instant and deterministic, and the eval shows where it stops. That is where the LLM earns its cost.
- **Wrong answers are the metric.** "Accuracy 95%" hides the difference between *asked back* (fine) and *confidently wrong* (harmful). They are counted separately.
- **Every clarification is a backlog item.** `sql/02_assistant_reports.sql` lists the questions the assistant had to ask about: each is a missing synonym or metric.
- **Same definitions everywhere.** On Databricks, `model.yml` maps to a Unity Catalog metric view, so dashboards, Genie and this assistant agree on revenue.

## Files

`semantic/model.yml` · `eval/golden.yml` · `src/assistant/{semantic,plan,planner,compiler,guard,assistant,evaluate,pipeline,generate,lake}.py` · `sql/01_setup.sql`, `02_assistant_reports.sql` · `deploy/` bundle · `docs/eval_report.md`, `docs/data_dictionary.md` · `INTERVIEW.md`
