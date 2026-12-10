"""Plan -> SQL, using only the semantic model. The planner never writes SQL."""
from __future__ import annotations

import re
from typing import Callable

from assistant.plan import Plan


def _aliases(sql: str) -> set[str]:
    return set(re.findall(r"\b([a-z])\.\w+", sql))


def _quote(v: str) -> str:
    return "'" + v.replace("'", "''") + "'"


def compile_plan(plan: Plan, m: dict, resolve: Callable[[str], str], metric_sql: dict[str, str] | None = None) -> str:
    """`metric_sql` overrides metric definitions (used only to show what raw-column definitions get wrong)."""
    msql = {k: (metric_sql or {}).get(k, v["sql"]) for k, v in m["metrics"].items()}
    dims = [(d, m["dimensions"][d]["sql"]) for d in plan.dimensions]
    mets = [(x, msql[x]) for x in plan.metrics]
    where = []
    if plan.time_start:
        where.append(f"{m['time_column']} >= DATE'{plan.time_start}'")
    if plan.time_end:
        where.append(f"{m['time_column']} < DATE'{plan.time_end}'")
    for d, vals in sorted(plan.filters.items()):
        where.append(f"{m['dimensions'][d]['sql']} IN ({', '.join(_quote(v) for v in vals)})")
    used = set().union(*(_aliases(s) for _, s in dims + mets), *(_aliases(w) for w in where)) - {"f"}
    sql = [f"SELECT {', '.join([f'{s} AS {n}' for n, s in dims] + [f'{s} AS {n}' for n, s in mets])}",
           f"FROM {resolve(m['tables']['f']['name'])} f"]
    for a in sorted(used):
        sql.append(f"LEFT JOIN {resolve(m['tables'][a]['name'])} {a} ON {m['tables'][a]['join']}")
    if where:
        sql.append("WHERE " + " AND ".join(where))
    if dims:
        sql.append("GROUP BY " + ", ".join(s for _, s in dims))
    limits = m["limits"]
    if plan.top:
        sql.append(f"ORDER BY {plan.metrics[0]} DESC, {', '.join(n for n, _ in dims) or '1'}")
        sql.append(f"LIMIT {plan.top}")
    else:
        if dims:
            sql.append("ORDER BY " + ", ".join(n for n, _ in dims))
        sql.append(f"LIMIT {limits['default_rows']}")
    return "\n".join(sql)


# What a quick text-to-SQL demo writes when it only sees the raw columns: every one of these is a real, common mistake.
RAW_COLUMN_METRICS = {
    "revenue": "ROUND(SUM(f.quantity * f.unit_price), 2)",                        # includes cancelled/returned, ignores discount
    "orders": "COUNT(f.order_id)",                                                 # counts lines, not orders
    "units": "SUM(f.quantity)",                                                    # includes cancelled orders
    "aov": "ROUND(AVG(f.quantity * f.unit_price), 2)",                             # average line, not average order
    "customers": "COUNT(DISTINCT f.customer_id)",                                  # anyone who ever ordered, even cancelled
    "returned_orders": "SUM(CASE WHEN f.status = 'returned' THEN 1 ELSE 0 END)",   # returned lines
    "return_rate": "ROUND(AVG(CASE WHEN f.status = 'returned' THEN 1.0 ELSE 0.0 END), 4)",  # per line, cancelled in the base
}
