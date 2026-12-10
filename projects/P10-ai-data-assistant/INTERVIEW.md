# P10 in an interview

## Two-minute story

"The business wanted to ask the sales data questions in English. The first demo, an LLM writing SQL against the raw tables, said
revenue last month was 438 thousand. The real number is 369: it had summed cancelled orders and ignored discounts, and nobody
could have told from the answer.

So I changed what the model is allowed to produce. It never writes SQL; it fills in a plan — metrics, dimensions, filters,
dates — using names from a semantic layer where every metric has one certified definition and an owner. The plan is checked
against the model and the actual filter values, compiled to SQL, and the SQL is parsed again before it runs: one bounded SELECT,
allowed tables, no personal columns. Injection attempts and requests for customer data are refused before any model is called.

I measured it with a 39-question golden set with hand-written reference SQL, and the number I report is wrong answers. With the
semantic layer it's zero; with raw-column definitions and the same parser it's 20 out of 22. The eval also caught a real bug: a
question about 'customer segment' was silently answered as a grand total. I fixed it with a rule: if the question names something
the plan didn't use, ask. It runs nightly as a regression test."

## CV bullets

- Built a **natural-language data assistant** on a governed **semantic layer**: the LLM produces a validated query plan, never SQL; 0 wrong answers on a 39-question golden set vs 20/22 wrong with raw-column definitions.
- Implemented **layered guardrails**: input screening (injection, DML, PII) before any model call, plan validation, **sqlglot** SQL policy checks, Unity Catalog masks.
- Designed the **evaluation**: hand-written reference SQL, wrong-answer rate as the headline metric, nightly regression job; found and fixed a silent mis-parse and a scoring-tolerance bug.
- Integrated **Claude** with JSON-schema structured outputs (enums from the semantic model), prompt caching and refusal fallback; tests use a fake client, the live eval is opt-in.

## Questions and answers

**1. Why not let the LLM write SQL directly?**
Three reasons: correctness (it doesn't know that revenue excludes cancelled orders unless you tell it every time), security (SQL is an open-ended language you then have to police), and consistency (two phrasings give two different SQLs). A plan is small, checkable and compiles to the same SQL every time.

**2. What is a semantic layer and why does it matter for AI?**
A single, owned definition of each business metric and dimension, with synonyms. Without it, every dashboard, notebook and chatbot computes revenue its own way. With it, the AI and the BI tools agree, and an answer can cite its definition. On Databricks that's Unity Catalog metric views; elsewhere dbt's semantic layer or LookML.

**3. How do you evaluate a text-to-SQL or NL-to-data system?**
A golden set of real questions with reference answers written independently (here, hand-written SQL), compared on result rows, not SQL text. Separate the outcomes: correct, wrong, asked back, refused. Include must-refuse and must-clarify cases. Run it on every change to prompts, model or semantic layer.

**4. Why is "wrong answers" the headline and not accuracy?**
Because the costs are asymmetric. "Which measure do you mean?" costs a few seconds. A confident wrong revenue number ends up in a board pack. A system with 90% accuracy and 0% wrong is far more useful than one with 95% accuracy and 5% wrong.

**5. How do you defend against prompt injection here?**
In layers. Screen the input before the LLM sees it. Constrain the output with a JSON schema whose enums are the allowed names. Validate the plan against the semantic model and the real filter values — `north' OR 1=1` isn't a region. Compile SQL yourself. Parse the final SQL and enforce a policy. Run under an identity that can only read, with masks on personal data. Any single layer can fail; all of them together make an injection pointless.

**6. How do you keep personal data out of answers?**
The semantic model has no PII dimensions (its validator refuses one); the input guard refuses requests for people's details; the SQL guard rejects personal columns outside aggregates (COUNT DISTINCT customer_id is fine, customer_id in the output isn't); and Unity Catalog masks those columns for the assistant's service principal.

**7. When is a rule-based planner enough, and when do you need an LLM?**
Rules handle the 80% of questions that use the business's own words, deterministically and for free. Paraphrases ("what did we bring in") need an LLM. Use the eval to see where rules stop, and keep the LLM inside the same plan → check → compile path so it can't do more damage than the rules.

**8. How would you improve it over time?**
Mine the log: every clarification is a missing synonym, metric or dimension; every refusal category is a signal (repeated injection attempts are a security conversation). Add the fixes to the semantic layer and the questions to the golden set, so the eval grows with real usage.

**9. How do you control cost and latency with an LLM planner?**
Refuse early (no call for blocked questions), keep the system prompt stable and sorted so it hits the prompt cache, ask for a small structured output, choose effort per route, and log latency per planner. Most traffic can go to the rule planner first, with the LLM only when rules can't place the question.

**10. What would you add for production?**
Row-level security by user (pass the asking user's identity, not a shared service principal); result caching; a feedback button whose "wrong" clicks become golden-set cases; charts for time series; and a published metric view so the assistant and dashboards share definitions.
