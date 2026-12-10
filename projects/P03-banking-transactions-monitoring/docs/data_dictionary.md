# Data dictionary: P03 banking

## silver_accounts
| Column | Type | Meaning |
|---|---|---|
| account_id | string | Account number (`ACC0001`) |
| customer_id | string | Owner |
| account_type | string | `current` or `savings` |
| opened_date | date | When the account was opened |
| opening_balance | decimal(18,2) | Balance at the end of `balance_as_of` |
| balance_as_of | date | Day before the first file; balances start the day after |
| last_activity_date | date | Last transaction before the feed starts (used by the dormant rule) |

## bronze_transactions
Every column of every file as a **string**, plus `_source_file` and `_file_date`. Nothing is removed here.

## silver_quarantine
| Column | Meaning |
|---|---|
| txn_id, account_id | As received |
| raw | The original row as JSON |
| reject_reason | `missing_txn_id`, `amount_not_numeric`, `amount_not_positive`, `bad_timestamp`, `bad_direction`, `unsupported_currency`, `unknown_account` |
| _source_file, _file_date, _run_id | Where and when it came in |

## silver_transactions (one row per txn_id)
| Column | Type | Meaning |
|---|---|---|
| txn_id | string | Unique transaction id from the payments hub |
| account_id | string | Account |
| txn_ts / txn_date | timestamp / date | When it happened |
| amount | decimal(18,2) | Always positive |
| direction | string | `CR` money in, `DR` money out |
| signed_amount | decimal(18,2) | `+amount` for CR, `-amount` for DR |
| channel | string | card, transfer, online, atm, cash |
| currency | string | `USD` |
| late_days | int | File date minus transaction date (0 = on time) |
| _source_file, _file_date, _run_id | | First file that delivered it |

## gold_daily_balances (one row per account per day)
| Column | Meaning |
|---|---|
| account_id, balance_date | Key |
| txn_count, net_amount | Movements that day |
| closing_balance | opening_balance + all movements up to and including that day |

## gold_alerts (one row per rule + account + transaction)
| Column | Meaning |
|---|---|
| alert_id | sha2(rule_id, account_id, txn_id): the same finding always has the same id |
| rule_id | LARGE_CASH, STRUCTURING, DORMANT_REACTIVATION, RAPID_PASS_THROUGH |
| account_id, txn_id, txn_ts, amount | The transaction that triggered it |
| details | Plain-English reason (window count and total, idle days, linked credit) |
| status | `open` on insert; investigators change it; the pipeline never overwrites it |
| first_seen_run, raised_at | When it was raised |

## gold_recon (one row per account per core balance day)
| Column | Meaning |
|---|---|
| account_id, balance_date | Key |
| core_balance | From the core banking file |
| lake_balance | From `gold_daily_balances` |
| difference | lake − core |
| status | `matched`, `break`, `missing_in_lake`, `missing_in_core` |

## ops_ingested_files / ops_runs
`ops_ingested_files`: file_name, file_date, run_id, ingested_at.
`ops_runs`: run_id, files, bronze, quarantined, inserted, duplicates, late, new_alerts, recon_breaks, run_at.
