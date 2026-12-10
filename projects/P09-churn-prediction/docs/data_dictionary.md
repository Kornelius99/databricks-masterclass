# Data dictionary · P09 churn prediction

## Raw (landing volume)

| File | Grain | Notes |
|---|---|---|
| customers.csv | customer | **Today's export**: `status`, `cancel_date`, current `plan`. Never a feature source for past dates |
| plans_at_signup.csv, plan_changes.csv | plan event | Build the plan in force on any date |
| cancellations.csv | cancellation | The label source |
| usage_daily.csv | customer × day | Minutes and data; contains duplicates and negative readings |
| tickets.csv | ticket | Support tickets with category |
| payments.csv | customer × month | Monthly bill result `paid` / `failed` |

## silver

| Table | Key | Notes |
|---|---|---|
| silver_usage | customer_id, usage_date | Deduplicated; bad rows go to `quarantine_usage` |
| silver_customers | customer_id | Static attributes + today's columns (`plan_today`, `status`, `cancel_date`) kept for audit only |
| silver_plan_history | customer_id, change_date | Signup plan has `change_date` NULL |
| silver_cancellations, silver_tickets, silver_payments | – | Typed copies |

## features_customer_monthly · key (customer_id, as_of)

One row for every customer who was a customer on `as_of` (signed up before it, not cancelled before it). Every value uses only data dated **before** `as_of`.

| Feature | Type | Definition | Why it matters |
|---|---|---|---|
| tenure_days | int | as_of − signup_date | New customers leave more |
| plan, monthly_fee | string, double | Plan in force on as_of (latest change before it) | Price sensitivity |
| contract | string | monthly / annual / two_year | Monthly contracts can leave any time |
| autopay | string | true / false | Manual payers fail and leave more |
| region | string | north / south / east / west | Network quality differs |
| minutes_30d, data_gb_30d | double | Usage in [as_of − 30, as_of) | Level of use |
| usage_trend | double | minutes_30d ÷ (minutes in the 60 days before ÷ 2 + 1); 1.0 if tenure < 90 days | **Fading usage**: the strongest single signal |
| active_days_30d | long | Days with any use in the last 30 | Engagement |
| days_since_last_use | int | as_of − last usage date (90 if none) | Gone quiet |
| tickets_30d, tickets_90d, network_tickets_90d | long | Support tickets opened | Frustration |
| failed_payments_90d | long | Failed monthly bills | Financial stress / intention to leave |

## labels_churn_30d · key (customer_id, as_of)

`churned_30d = 1` if the customer cancelled in **[as_of, as_of + 30 days)**. Written only when the whole window is in the data.

## gold_churn_scores · key (customer_id, as_of)

| Column | Meaning |
|---|---|
| churn_probability | Model output, 0–1 (calibrated) |
| risk_rank, risk_band | Rank within the month; high ≥ 0.30, medium ≥ 0.10 |
| expected_value | p × 25% save rate × 12 × monthly_fee − 10 offer cost |
| call | expected_value > 0: on the retention call list |
| model_version | Registered model version that produced the score |

## Monitoring

| Table | Columns |
|---|---|
| ops_feature_drift | as_of, feature, psi, status (ok < 0.10 ≤ warn < 0.25 ≤ alert) |
| ops_model_performance | as_of, customers, churned, called, called_and_churned, precision_called, recall_called, base_rate |
