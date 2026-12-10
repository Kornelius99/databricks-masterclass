# P01 · SQL foundations for data engineers

From zero to a business report you can trust. A telecom sales team: 5 agents, 10 orders, and two hidden problems.

## Files
| File | What it does |
|---|---|
| `01_setup.sql` | Creates `employees` and `sales_orders` and loads the data |
| `02_lesson.sql` | Every query from the video, in order |
| `notebook.py` | The whole lesson as a Databricks notebook |

## The data
**employees**: 101 Aisha (Mobile, UK), 102 Diego (Broadband, Spain), 103 Mei (Mobile, Singapore), 104 Tom (Broadband, USA), 105 Priya (Mobile, India, new joiner).

**sales_orders**: orders 1001 to 1010. Two rows are messy on purpose:
- **1009** belongs to employee **999**, who doesn't exist (an *orphan row*).
- **1010** has a **NULL amount**, because the sale is still pending.

## What you learn
- `CREATE TABLE`, `INSERT`, `SELECT`, `WHERE`, `AND`/`OR`, `IN`, `BETWEEN`, `ORDER BY`, `LIMIT`
- `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `GROUP BY`, `HAVING`
- `INNER JOIN`, `LEFT JOIN`, and the anti-join (`LEFT JOIN ... WHERE right.key IS NULL`)
- The order SQL actually runs in: FROM → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT

## The traps
| Trap | What happens | Fix |
|---|---|---|
| `WHERE amount = NULL` | Returns **0 rows**: NULL means unknown, so the comparison is never true | `IS NULL` |
| `COUNT(*)` vs `COUNT(amount)` | **10 vs 9**: COUNT of a column skips NULLs | Choose on purpose |
| Alias in `WHERE` | Error: `UNRESOLVED_COLUMN`, because WHERE runs before SELECT | Repeat the expression, or use a sub-query/CTE |
| `INNER JOIN` | Silently drops orphan order 1009 (300.00) | Check for orphans; report them as "unassigned" |
| A report that "looks right" | Source total **5,850.00**, report total **5,550.00** | Always reconcile against the source |

## The commission report
Commission is 8.50 per **completed** order (pending orders don't count):

| employee_name | orders | revenue | commission |
|---|---|---|---|
| Mei | 3 | 1950.00 | 25.50 |
| Tom | 2 | 1600.00 | 17.00 |
| Aisha | 2 | 1200.00 | 17.00 |
| Diego | 1 | 800.00 | 8.50 |
| Priya | 0 | 0.00 | 0.00 |

## Production notes
- Keep commission rates in a table (by campaign and date), never hard-coded.
- Show orphan orders on an "unassigned" line so totals always match.
- Make checks fail the pipeline: orphans > 0, or totals that don't reconcile.
- Databricks accepts PRIMARY and FOREIGN KEY constraints but treats them as **informational**: it won't reject bad rows for you.

## Interview questions
1. **WHERE vs HAVING?** WHERE filters rows before grouping; HAVING filters groups after.
2. **COUNT(\*) vs COUNT(col)?** COUNT(\*) counts rows; COUNT(col) skips NULLs.
3. **INNER vs LEFT JOIN?** INNER keeps matches only; LEFT keeps every row from the left table.
4. **Why does `= NULL` return nothing?** NULL is unknown, so the comparison is never true. Use `IS NULL`.
5. **Why can't WHERE use a SELECT alias?** WHERE runs before SELECT, so the alias doesn't exist yet.
6. **How do you find rows with no match?** LEFT JOIN, then `WHERE right_key IS NULL` (anti-join).
7. **Why avoid `SELECT *` in production?** It reads columns you don't need, and breaks or changes silently when columns change.
8. **DELETE vs TRUNCATE vs DROP?** Some rows / all rows (table kept) / the whole table.
9. **Does Databricks enforce foreign keys?** No, they're informational only.
10. **How do you know a report is complete?** Reconcile its totals against the source and explain any difference.

## Homework (10 marks)
Use the same two tables.
1. All Broadband employees
2. Orders over 600, largest first
3. Count of orders per product
4. Revenue per country (hint: JOIN)
5. Employees with exactly 2 orders
6. Average completed order amount per campaign
7. Orders placed after 10 Nov that are still pending
8. The single best-selling agent, using ORDER BY and LIMIT
9. Revenue per campaign **including** the orphan order
10. One query that returns source_total, report_total and the difference

Answers are published with P02.
