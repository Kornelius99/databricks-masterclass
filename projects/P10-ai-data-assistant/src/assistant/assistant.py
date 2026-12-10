"""Question -> guard -> plan -> check -> compile -> check SQL -> run -> answer with definitions. Every step is logged."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from assistant import guard
from assistant.compiler import compile_plan
from assistant.lake import Lake
from assistant.plan import Plan, PlanError, check


@dataclass
class Answer:
    question: str
    decision: str                       # answer | clarify | refuse | error
    text: str
    plan: Plan | None = None
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    definitions: dict[str, str] = field(default_factory=dict)
    category: str = ""
    ms: int = 0


def _fmt(v, kind: str) -> str:
    if v is None:
        return "n/a"
    v = float(v) if isinstance(v, Decimal) else v
    return {"money": f"{v:,.2f}", "percent": f"{v:.1%}", "count": f"{int(v):,}"}.get(kind, str(v))


class Assistant:
    def __init__(self, lake: Lake, m: dict, values: dict[str, list[str]], planner, user: str = "analyst",
                 metric_sql: dict[str, str] | None = None, check_sql: bool = True):
        self.lake, self.m, self.values, self.planner, self.user = lake, m, values, planner, user
        self.metric_sql, self.check_sql = metric_sql, check_sql
        self.tables = {t["name"] for t in m["tables"].values()}
        self.pii = {c.split(".")[1] for c in m["pii"]["columns"]}
        self._log: list[tuple] = []

    def resolve(self, table: str) -> str:
        return f"{self.lake.catalog}.{table}" if self.lake.catalog else table

    def ask(self, question: str) -> Answer:
        t0 = time.perf_counter()
        a = self._ask(question)
        a.ms = int((time.perf_counter() - t0) * 1000)
        self._log.append((datetime.now(timezone.utc).replace(tzinfo=None), self.user, self.planner.name, question, a.decision,
                          a.category, json.dumps(a.plan.to_dict()) if a.plan else None, a.sql, len(a.rows), a.ms))
        return a

    def _ask(self, question: str) -> Answer:
        if (refused := guard.check_input(question, self.m)) is not None:
            return Answer(question, "refuse", refused[1], category=refused[0])
        try:
            plan = check(self.planner.plan(question), self.m, self.values)
        except PlanError as e:
            return Answer(question, "error", f"The plan was rejected: {e}", category="invalid_plan")
        if plan.decision != "answer":
            return Answer(question, plan.decision, plan.reason, plan=plan, category=plan.category)
        sql = compile_plan(plan, self.m, self.resolve, self.metric_sql)
        if self.check_sql:
            try:
                guard.check_sql(sql, self.tables, self.pii, self.m["limits"]["max_rows"])
            except guard.SqlRejected as e:
                return Answer(question, "error", f"Query blocked: {e}", plan=plan, sql=sql, category="sql_rejected")
        df = self.lake.spark.sql(sql)
        rows = [tuple(r) for r in df.collect()]
        defs = {k: f"{self.m['metrics'][k]['description']} (owner: {self.m['metrics'][k]['owner']})" for k in plan.metrics}
        return Answer(question, "answer", self._summary(plan, df.columns, rows), plan=plan, sql=sql,
                      columns=df.columns, rows=rows, definitions=defs)

    def _summary(self, plan: Plan, cols: list[str], rows: list[tuple]) -> str:
        fmt = {k: self.m["metrics"][k]["format"] for k in plan.metrics}
        where = "".join(f", {d} = {'/'.join(v)}" for d, v in sorted(plan.filters.items()))
        head = f"{' and '.join(plan.metrics)} ({plan.time_label}{where})"
        if not rows:
            return f"No data for {head}."
        nd = len(plan.dimensions)
        if nd == 0:
            return f"{head}: " + ", ".join(f"{k} {_fmt(v, fmt[k])}" for k, v in zip(plan.metrics, rows[0])) + "."
        shown = rows[:5]
        parts = [" / ".join(str(x) for x in r[:nd]) + ": " + ", ".join(_fmt(v, fmt[k]) for k, v in zip(plan.metrics, r[nd:]))
                 for r in shown]
        more = f" (+{len(rows) - 5} more rows)" if len(rows) > 5 else ""
        return f"{head} by {', '.join(plan.dimensions)}: " + "; ".join(parts) + more + "."

    def flush(self) -> int:
        """Write the buffered question log (one Delta commit per batch, not per question)."""
        if not self._log:
            return 0
        df = self.lake.spark.createDataFrame(self._log, "asked_at timestamp, user_name string, planner string, question string, "
                                                        "decision string, category string, plan string, sql string, "
                                                        "rows_returned long, latency_ms long")
        self.lake.write(df, "ops_assistant_log", mode="append")
        n, self._log = len(self._log), []
        return n
